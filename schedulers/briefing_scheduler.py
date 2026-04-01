"""
Scheduled briefing system for the Crypto Trading Bot.

Provides BriefingScheduler class and job functions for generating and sending
periodic market briefings via Telegram, including morning opening reports,
4-hourly briefings, and end-of-day closing reports.

Uses ReportGenerator for AI-powered analysis and TelegramNotifier for delivery.
"""

import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from pathlib import Path

from analysis.report_generator import ReportGenerator
from notifications.telegram_bot import TelegramNotifier
from data.database import Database
from config import BotConfig

logger = logging.getLogger(__name__)


class BriefingScheduler:
    """
    Manages scheduled generation and delivery of market briefings.
    
    Handles:
    - 4-hourly market briefings
    - Morning opening reports
    - End-of-day closing reports
    - Database audit logging
    - Duplicate prevention via last_run tracking
    """
    
    def __init__(
        self,
        report_generator: Optional[ReportGenerator] = None,
        telegram_notifier: Optional[TelegramNotifier] = None,
        database: Optional[Database] = None
    ):
        """
        Initialize BriefingScheduler.
        
        Args:
            report_generator: ReportGenerator instance. If None, creates new one.
            telegram_notifier: TelegramNotifier instance. If None, creates new one.
            database: Database instance. If None, creates new one.
        """
        self.report_generator = report_generator or ReportGenerator()
        self.telegram_notifier = telegram_notifier or TelegramNotifier()
        self.database = database or Database(Path(BotConfig.DATA_DIR) / "bot.db")
        
        # Track last run times to prevent duplicates
        self.last_briefing_time: Optional[datetime] = None
        self.last_opening_time: Optional[datetime] = None
        self.last_closing_time: Optional[datetime] = None
    
    def _init_audit_table(self) -> None:
        """Initialize the briefing_reports audit table if it doesn't exist."""
        try:
            with self.database.connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS briefing_reports (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        report_type TEXT NOT NULL,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                        content TEXT NOT NULL,
                        content_length INTEGER,
                        sent_via_telegram BOOLEAN DEFAULT 0,
                        success BOOLEAN DEFAULT 0,
                        error_message TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.commit()
                logger.debug("Briefing reports audit table initialized")
        except Exception as e:
            logger.error(f"Failed to initialize audit table: {e}")
    
    def _log_report_to_db(
        self,
        report_type: str,
        content: str,
        sent_via_telegram: bool,
        success: bool,
        error_message: Optional[str] = None
    ) -> None:
        """
        Log briefing report to database for audit purposes.
        
        Args:
            report_type: Type of report (BRIEFING, OPENING, CLOSING)
            content: Full report content
            sent_via_telegram: Whether it was sent via Telegram
            success: Whether operation was successful
            error_message: Error message if operation failed
        """
        try:
            with self.database.connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO briefing_reports 
                    (report_type, content, content_length, sent_via_telegram, success, error_message)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    report_type,
                    content,
                    len(content),
                    1 if sent_via_telegram else 0,
                    1 if success else 0,
                    error_message
                ))
                conn.commit()
                logger.debug(
                    f"Logged {report_type} report to database: "
                    f"{len(content)} chars, success={success}"
                )
        except Exception as e:
            logger.error(f"Failed to log report to database: {e}")
    
    async def run_briefing(self) -> Dict[str, Any]:
        """
        Generate and send a 4-hourly market briefing.
        
        Returns:
            Dictionary with operation results:
            - success: Whether operation succeeded
            - report_type: Type of report generated
            - message_length: Length of generated message
            - sent: Whether sent via Telegram
            - timestamp: When the briefing was generated
            - error: Error message if operation failed
        """
        logger.info("Starting market briefing generation")
        
        try:
            # Check if we already ran recently (prevent duplicates within 30 minutes)
            if self.last_briefing_time:
                time_since_last = datetime.now() - self.last_briefing_time
                if time_since_last < timedelta(minutes=30):
                    logger.info(
                        f"Skipping briefing: last run was {time_since_last.total_seconds():.0f}s ago"
                    )
                    return {
                        'success': False,
                        'report_type': 'BRIEFING',
                        'message_length': 0,
                        'sent': False,
                        'timestamp': datetime.now().isoformat(),
                        'error': 'Duplicate prevention: too soon since last run'
                    }
            
            # Generate briefing report
            logger.debug("Calling ReportGenerator.generate_briefing()")
            report_content = self.report_generator.generate_briefing()
            
            if not report_content:
                logger.error("ReportGenerator returned empty briefing")
                self._log_report_to_db(
                    report_type='BRIEFING',
                    content='',
                    sent_via_telegram=False,
                    success=False,
                    error_message='ReportGenerator returned empty content'
                )
                return {
                    'success': False,
                    'report_type': 'BRIEFING',
                    'message_length': 0,
                    'sent': False,
                    'timestamp': datetime.now().isoformat(),
                    'error': 'ReportGenerator returned empty content'
                }
            
            logger.debug(f"Generated briefing report: {len(report_content)} characters")
            
            # Send via Telegram
            logger.debug("Sending briefing via Telegram")
            success = await self.telegram_notifier.send_report(
                report_type='BRIEFING',
                content=report_content
            )
            
            # Log to database
            self._log_report_to_db(
                report_type='BRIEFING',
                content=report_content,
                sent_via_telegram=True,
                success=success
            )
            
            # Update last run time
            self.last_briefing_time = datetime.now()
            
            if success:
                logger.info(f"Briefing sent successfully ({len(report_content)} chars)")
            else:
                logger.warning(f"Failed to send briefing via Telegram")
            
            return {
                'success': success,
                'report_type': 'BRIEFING',
                'message_length': len(report_content),
                'sent': success,
                'timestamp': datetime.now().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Error generating/sending briefing: {e}", exc_info=True)
            self._log_report_to_db(
                report_type='BRIEFING',
                content='',
                sent_via_telegram=False,
                success=False,
                error_message=str(e)
            )
            return {
                'success': False,
                'report_type': 'BRIEFING',
                'message_length': 0,
                'sent': False,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
    
    async def run_opening_report(self) -> Dict[str, Any]:
        """
        Generate and send a morning opening report.
        
        Returns:
            Dictionary with operation results:
            - success: Whether operation succeeded
            - report_type: Type of report generated
            - message_length: Length of generated message
            - sent: Whether sent via Telegram
            - timestamp: When the report was generated
            - error: Error message if operation failed
        """
        logger.info("Starting morning opening report generation")
        
        try:
            # Check if we already ran today
            if self.last_opening_time:
                time_since_last = datetime.now() - self.last_opening_time
                # Prevent running more than once per 23 hours
                if time_since_last < timedelta(hours=23):
                    logger.info(
                        f"Skipping opening report: last run was {time_since_last.total_seconds():.0f}s ago"
                    )
                    return {
                        'success': False,
                        'report_type': 'OPENING',
                        'message_length': 0,
                        'sent': False,
                        'timestamp': datetime.now().isoformat(),
                        'error': 'Duplicate prevention: already ran today'
                    }
            
            # Generate opening report
            logger.debug("Calling ReportGenerator.generate_opening_report()")
            report_content = self.report_generator.generate_opening_report()
            
            if not report_content:
                logger.error("ReportGenerator returned empty opening report")
                self._log_report_to_db(
                    report_type='OPENING',
                    content='',
                    sent_via_telegram=False,
                    success=False,
                    error_message='ReportGenerator returned empty content'
                )
                return {
                    'success': False,
                    'report_type': 'OPENING',
                    'message_length': 0,
                    'sent': False,
                    'timestamp': datetime.now().isoformat(),
                    'error': 'ReportGenerator returned empty content'
                }
            
            logger.debug(f"Generated opening report: {len(report_content)} characters")
            
            # Send via Telegram
            logger.debug("Sending opening report via Telegram")
            success = await self.telegram_notifier.send_report(
                report_type='DAILY',
                content=report_content
            )
            
            # Log to database
            self._log_report_to_db(
                report_type='OPENING',
                content=report_content,
                sent_via_telegram=True,
                success=success
            )
            
            # Update last run time
            self.last_opening_time = datetime.now()
            
            if success:
                logger.info(f"Opening report sent successfully ({len(report_content)} chars)")
            else:
                logger.warning(f"Failed to send opening report via Telegram")
            
            return {
                'success': success,
                'report_type': 'OPENING',
                'message_length': len(report_content),
                'sent': success,
                'timestamp': datetime.now().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Error generating/sending opening report: {e}", exc_info=True)
            self._log_report_to_db(
                report_type='OPENING',
                content='',
                sent_via_telegram=False,
                success=False,
                error_message=str(e)
            )
            return {
                'success': False,
                'report_type': 'OPENING',
                'message_length': 0,
                'sent': False,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
    
    async def run_closing_report(self) -> Dict[str, Any]:
        """
        Generate and send an end-of-day closing report.
        
        Returns:
            Dictionary with operation results:
            - success: Whether operation succeeded
            - report_type: Type of report generated
            - message_length: Length of generated message
            - sent: Whether sent via Telegram
            - timestamp: When the report was generated
            - error: Error message if operation failed
        """
        logger.info("Starting end-of-day closing report generation")
        
        try:
            # Check if we already ran today
            if self.last_closing_time:
                time_since_last = datetime.now() - self.last_closing_time
                # Prevent running more than once per 23 hours
                if time_since_last < timedelta(hours=23):
                    logger.info(
                        f"Skipping closing report: last run was {time_since_last.total_seconds():.0f}s ago"
                    )
                    return {
                        'success': False,
                        'report_type': 'CLOSING',
                        'message_length': 0,
                        'sent': False,
                        'timestamp': datetime.now().isoformat(),
                        'error': 'Duplicate prevention: already ran today'
                    }
            
            # Generate closing report
            logger.debug("Calling ReportGenerator.generate_closing_report()")
            report_content = self.report_generator.generate_closing_report()
            
            if not report_content:
                logger.error("ReportGenerator returned empty closing report")
                self._log_report_to_db(
                    report_type='CLOSING',
                    content='',
                    sent_via_telegram=False,
                    success=False,
                    error_message='ReportGenerator returned empty content'
                )
                return {
                    'success': False,
                    'report_type': 'CLOSING',
                    'message_length': 0,
                    'sent': False,
                    'timestamp': datetime.now().isoformat(),
                    'error': 'ReportGenerator returned empty content'
                }
            
            logger.debug(f"Generated closing report: {len(report_content)} characters")
            
            # Send via Telegram
            logger.debug("Sending closing report via Telegram")
            success = await self.telegram_notifier.send_report(
                report_type='DAILY',
                content=report_content
            )
            
            # Log to database
            self._log_report_to_db(
                report_type='CLOSING',
                content=report_content,
                sent_via_telegram=True,
                success=success
            )
            
            # Update last run time
            self.last_closing_time = datetime.now()
            
            if success:
                logger.info(f"Closing report sent successfully ({len(report_content)} chars)")
            else:
                logger.warning(f"Failed to send closing report via Telegram")
            
            return {
                'success': success,
                'report_type': 'CLOSING',
                'message_length': len(report_content),
                'sent': success,
                'timestamp': datetime.now().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Error generating/sending closing report: {e}", exc_info=True)
            self._log_report_to_db(
                report_type='CLOSING',
                content='',
                sent_via_telegram=False,
                success=False,
                error_message=str(e)
            )
            return {
                'success': False,
                'report_type': 'CLOSING',
                'message_length': 0,
                'sent': False,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }


# Global scheduler instance
_scheduler_instance: Optional[BriefingScheduler] = None


def _get_scheduler() -> BriefingScheduler:
    """Get or create the global BriefingScheduler instance."""
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = BriefingScheduler()
        _scheduler_instance._init_audit_table()
    return _scheduler_instance


def run_briefing_job() -> Dict[str, Any]:
    """
    APScheduler job function for 4-hourly market briefings.
    
    This function is designed to be called by APScheduler on a periodic basis
    (typically every 4 hours).
    
    Returns:
        Dictionary with operation results containing:
        - success: Whether the briefing was generated and sent
        - report_type: 'BRIEFING'
        - message_length: Number of characters in generated message
        - sent: Whether it was successfully sent via Telegram
        - timestamp: When the operation completed
        - error: Error message if operation failed (optional)
    
    Notes:
        - Prevents duplicate runs within 30 minutes
        - Logs all results to database for audit
        - Handles all errors gracefully (doesn't crash scheduler)
    """
    try:
        logger.info("run_briefing_job started")
        scheduler = _get_scheduler()
        
        # Run async function in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(scheduler.run_briefing())
        finally:
            loop.close()
        
        return result
    
    except Exception as e:
        logger.error(f"Unexpected error in run_briefing_job: {e}", exc_info=True)
        return {
            'success': False,
            'report_type': 'BRIEFING',
            'message_length': 0,
            'sent': False,
            'timestamp': datetime.now().isoformat(),
            'error': f"Job execution failed: {str(e)}"
        }


def run_opening_report_job() -> Dict[str, Any]:
    """
    APScheduler job function for morning opening reports.
    
    This function is designed to be called by APScheduler on a periodic basis
    (typically at market open, e.g., 08:00 AM).
    
    Returns:
        Dictionary with operation results containing:
        - success: Whether the report was generated and sent
        - report_type: 'OPENING'
        - message_length: Number of characters in generated message
        - sent: Whether it was successfully sent via Telegram
        - timestamp: When the operation completed
        - error: Error message if operation failed (optional)
    
    Notes:
        - Prevents running more than once per 23 hours
        - Logs all results to database for audit
        - Handles all errors gracefully (doesn't crash scheduler)
    """
    try:
        logger.info("run_opening_report_job started")
        scheduler = _get_scheduler()
        
        # Run async function in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(scheduler.run_opening_report())
        finally:
            loop.close()
        
        return result
    
    except Exception as e:
        logger.error(f"Unexpected error in run_opening_report_job: {e}", exc_info=True)
        return {
            'success': False,
            'report_type': 'OPENING',
            'message_length': 0,
            'sent': False,
            'timestamp': datetime.now().isoformat(),
            'error': f"Job execution failed: {str(e)}"
        }


def run_closing_report_job() -> Dict[str, Any]:
    """
    APScheduler job function for end-of-day closing reports.
    
    This function is designed to be called by APScheduler on a periodic basis
    (typically at market close, e.g., 04:00 PM).
    
    Returns:
        Dictionary with operation results containing:
        - success: Whether the report was generated and sent
        - report_type: 'CLOSING'
        - message_length: Number of characters in generated message
        - sent: Whether it was successfully sent via Telegram
        - timestamp: When the operation completed
        - error: Error message if operation failed (optional)
    
    Notes:
        - Prevents running more than once per 23 hours
        - Logs all results to database for audit
        - Handles all errors gracefully (doesn't crash scheduler)
    """
    try:
        logger.info("run_closing_report_job started")
        scheduler = _get_scheduler()
        
        # Run async function in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(scheduler.run_closing_report())
        finally:
            loop.close()
        
        return result
    
    except Exception as e:
        logger.error(f"Unexpected error in run_closing_report_job: {e}", exc_info=True)
        return {
            'success': False,
            'report_type': 'CLOSING',
            'message_length': 0,
            'sent': False,
            'timestamp': datetime.now().isoformat(),
            'error': f"Job execution failed: {str(e)}"
        }
