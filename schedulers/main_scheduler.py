"""
APScheduler setup for the Crypto Trading Bot.

Manages scheduled jobs for:
- Market data monitoring
- Alert checking
- Daily briefings

Uses BackgroundScheduler for async compatibility.
"""

import logging
import signal
import sys
from typing import Dict, Optional, Callable
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.job import Job
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED

from config.settings import BotConfig
from schedulers.briefing_scheduler import (
    run_briefing_job,
    run_opening_report_job,
    run_closing_report_job
)

logger = logging.getLogger(__name__)


class BotScheduler:
    """
    Manages scheduled jobs for the trading bot using APScheduler.
    
    Provides async-compatible background scheduling with graceful shutdown
    and error handling.
    """
    
    def __init__(self):
        """Initialize the scheduler."""
        self.scheduler = BackgroundScheduler()
        self.jobs: Dict[str, Job] = {}
        self._setup_signal_handlers()
        
    def _setup_signal_handlers(self) -> None:
        """Setup graceful shutdown handlers for SIGTERM and SIGINT."""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, shutting down gracefully...")
            self.stop()
            sys.exit(0)
        
        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)
    
    def start(self) -> None:
        """
        Start the background scheduler.
        
        Raises:
            RuntimeError: If scheduler is already running.
        """
        if self.scheduler.running:
            logger.warning("Scheduler is already running")
            return
        
        # Setup event listener for error handling
        self.scheduler.add_listener(
            self._on_job_event,
            EVENT_JOB_ERROR | EVENT_JOB_EXECUTED
        )
        
        self.scheduler.start()
        logger.info("Bot scheduler started successfully")
    
    def stop(self) -> None:
        """
        Stop the scheduler gracefully.
        
        Waits for running jobs to complete (within 30 seconds).
        """
        if not self.scheduler.running:
            logger.warning("Scheduler is not running")
            return
        
        try:
            self.scheduler.shutdown(wait=True)
            logger.info("Bot scheduler stopped successfully")
        except Exception as e:
            logger.error(f"Error during scheduler shutdown: {e}", exc_info=True)
    
    def add_market_monitor_job(
        self,
        job_func: Callable,
        interval_seconds: int = BotConfig.MARKET_UPDATE_INTERVAL
    ) -> Job:
        """
        Add a recurring job for market data monitoring.
        
        Args:
            job_func: Callable to execute for market monitoring
            interval_seconds: Interval between executions in seconds
        
        Returns:
            APScheduler Job object
        
        Raises:
            ValueError: If interval_seconds is less than 10
        """
        if interval_seconds < 10:
            raise ValueError("Market monitor interval must be at least 10 seconds")
        
        job = self.scheduler.add_job(
            self._wrap_job(job_func, "market_monitor"),
            IntervalTrigger(seconds=interval_seconds),
            id="market_monitor",
            name="Market Data Monitor",
            replace_existing=True,
            misfire_grace_time=30,  # Allow 30s grace for missed execution
            coalesce=True,  # Skip missed jobs if running late
            max_instances=1,  # Only one instance at a time
        )
        
        self.jobs["market_monitor"] = job
        logger.info(f"Market monitor job added (interval: {interval_seconds}s)")
        return job
    
    def add_alert_monitor_job(
        self,
        job_func: Callable,
        interval_seconds: int = 300  # 5 minutes default
    ) -> Job:
        """
        Add a recurring job for alert checking.
        
        Args:
            job_func: Callable to execute for alert monitoring
            interval_seconds: Interval between executions in seconds (default: 300)
        
        Returns:
            APScheduler Job object
        
        Raises:
            ValueError: If interval_seconds is less than 30
        """
        if interval_seconds < 30:
            raise ValueError("Alert monitor interval must be at least 30 seconds")
        
        job = self.scheduler.add_job(
            self._wrap_job(job_func, "alert_monitor"),
            IntervalTrigger(seconds=interval_seconds),
            id="alert_monitor",
            name="Alert Monitor",
            replace_existing=True,
            misfire_grace_time=60,  # Allow 60s grace for missed execution
            coalesce=True,
            max_instances=1,
        )
        
        self.jobs["alert_monitor"] = job
        logger.info(f"Alert monitor job added (interval: {interval_seconds}s)")
        return job
    
    def add_briefing_jobs(
        self,
        hours: Optional[list[int]] = None
    ) -> list[Job]:
        """
        Add scheduled jobs for daily briefings at specific hours.
        
        Args:
            hours: List of hours (0-23) to schedule briefings.
                   Defaults to BotConfig.BRIEFING_HOURS
        
        Returns:
            List of APScheduler Job objects
        
        Raises:
            ValueError: If hours contains invalid values
        """
        if hours is None:
            hours = BotConfig.BRIEFING_HOURS
        
        # Validate hours
        for hour in hours:
            if not isinstance(hour, int) or hour < 0 or hour > 23:
                raise ValueError(f"Invalid hour: {hour}. Must be 0-23")
        
        briefing_jobs = []
        
        for hour in sorted(set(hours)):  # Remove duplicates and sort
            job_id = f"briefing_{hour:02d}:00"
            
            job = self.scheduler.add_job(
                self._wrap_job(run_briefing_job, job_id),
                CronTrigger(hour=hour, minute=0, second=0),
                id=job_id,
                name=f"Daily Briefing {hour:02d}:00",
                replace_existing=True,
                misfire_grace_time=300,  # Allow 5 min grace
                coalesce=True,
                max_instances=1,
            )
            
            self.jobs[job_id] = job
            briefing_jobs.append(job)
            logger.info(f"Briefing job added for {hour:02d}:00")
        
        return briefing_jobs
    
    def add_opening_report_job(self, hour: int = 8) -> Job:
        """
        Schedule morning opening report.
        
        Args:
            hour: Hour of day to schedule report (0-23, default: 8)
        
        Returns:
            APScheduler Job object
        
        Raises:
            ValueError: If hour is not between 0-23
        """
        if not isinstance(hour, int) or hour < 0 or hour > 23:
            raise ValueError(f"Invalid hour: {hour}. Must be 0-23")
        
        job_id = "opening_report"
        
        job = self.scheduler.add_job(
            self._wrap_job(run_opening_report_job, job_id),
            CronTrigger(hour=hour, minute=0, second=0),
            id=job_id,
            name=f"Opening Report {hour:02d}:00",
            replace_existing=True,
            misfire_grace_time=300,  # Allow 5 min grace
            coalesce=True,
            max_instances=1,
        )
        
        self.jobs[job_id] = job
        logger.info(f"Opening report job added for {hour:02d}:00")
        return job
    
    def add_closing_report_job(self, hour: int = 18) -> Job:
        """
        Schedule daily closing report.
        
        Args:
            hour: Hour of day to schedule report (0-23, default: 18)
        
        Returns:
            APScheduler Job object
        
        Raises:
            ValueError: If hour is not between 0-23
        """
        if not isinstance(hour, int) or hour < 0 or hour > 23:
            raise ValueError(f"Invalid hour: {hour}. Must be 0-23")
        
        job_id = "closing_report"
        
        job = self.scheduler.add_job(
            self._wrap_job(run_closing_report_job, job_id),
            CronTrigger(hour=hour, minute=0, second=0),
            id=job_id,
            name=f"Closing Report {hour:02d}:00",
            replace_existing=True,
            misfire_grace_time=300,  # Allow 5 min grace
            coalesce=True,
            max_instances=1,
        )
        
        self.jobs[job_id] = job
        logger.info(f"Closing report job added for {hour:02d}:00")
        return job
    
    def get_job_status(self) -> Dict:
        """
        Get status of all scheduled jobs.
        
        Returns:
            Dictionary with job information including:
            - job_id: Unique identifier
            - name: Job name
            - next_run_time: When job will run next
            - status: 'active' or 'paused'
            - trigger: Trigger description
        """
        status = {
            "scheduler_running": self.scheduler.running,
            "total_jobs": len(self.scheduler.get_jobs()),
            "jobs": []
        }
        
        for job in self.scheduler.get_jobs():
            status["jobs"].append({
                "job_id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "status": "active",
                "trigger": str(job.trigger),
            })
        
        return status
    
    def pause_job(self, job_id: str) -> bool:
        """
        Pause a specific job.
        
        Args:
            job_id: ID of the job to pause
        
        Returns:
            True if successful, False if job not found
        """
        job = self.scheduler.get_job(job_id)
        if job:
            job.pause()
            logger.info(f"Job '{job_id}' paused")
            return True
        
        logger.warning(f"Job '{job_id}' not found")
        return False
    
    def resume_job(self, job_id: str) -> bool:
        """
        Resume a paused job.
        
        Args:
            job_id: ID of the job to resume
        
        Returns:
            True if successful, False if job not found
        """
        job = self.scheduler.get_job(job_id)
        if job:
            job.resume()
            logger.info(f"Job '{job_id}' resumed")
            return True
        
        logger.warning(f"Job '{job_id}' not found")
        return False
    
    def remove_job(self, job_id: str) -> bool:
        """
        Remove a scheduled job.
        
        Args:
            job_id: ID of the job to remove
        
        Returns:
            True if successful, False if job not found
        """
        try:
            self.scheduler.remove_job(job_id)
            if job_id in self.jobs:
                del self.jobs[job_id]
            logger.info(f"Job '{job_id}' removed")
            return True
        except Exception as e:
            logger.warning(f"Job '{job_id}' not found: {e}")
            return False
    
    def _wrap_job(self, job_func: Callable, job_id: str) -> Callable:
        """
        Wrap a job function with error handling.
        
        Ensures exceptions don't crash the scheduler and are properly logged.
        
        Args:
            job_func: The actual job function to wrap
            job_id: ID of the job for logging
        
        Returns:
            Wrapped function that catches exceptions
        """
        def wrapped(*args, **kwargs):
            try:
                logger.debug(f"Starting job: {job_id}")
                result = job_func(*args, **kwargs)
                logger.debug(f"Job {job_id} completed successfully")
                return result
            except Exception as e:
                logger.error(
                    f"Error in job '{job_id}': {str(e)}",
                    exc_info=True
                )
                # Don't re-raise - let scheduler continue
        
        wrapped.__name__ = f"wrapped_{job_id}"
        return wrapped
    
    def _on_job_event(self, event) -> None:
        """
        Handle APScheduler events (success and errors).
        
        Args:
            event: APScheduler JobEvent
        """
        if event.exception:
            logger.error(
                f"Job '{event.job_id}' failed: {event.exception}",
                exc_info=event.exc_info
            )
        else:
            logger.debug(f"Job '{event.job_id}' executed successfully")
