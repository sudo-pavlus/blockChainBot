#!/usr/bin/env python3
"""
Main entry point for the Crypto Trading Bot.

Orchestrates the entire bot lifecycle:
- Database initialization
- Logging setup
- Scheduler startup
- Twitter scraper (optional)
- Graceful shutdown handling
- Health monitoring

Usage:
    python scripts/run_bot.py [options]
    
    python scripts/run_bot.py                    # Normal operation
    python scripts/run_bot.py --init-db          # Initialize DB and exit
    python scripts/run_bot.py --dry-run          # Initialize but don't start
    python scripts/run_bot.py --backfill-days 7  # Backfill 7 days of data
    python scripts/run_bot.py --no-twitter       # Skip Twitter scraper
    python scripts/run_bot.py --log-level DEBUG  # Override log level
"""

import argparse
import signal
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Core imports
from config import (
    setup_logging,
    get_logger,
    BotConfig,
    get_non_stablecoin_symbols,
)
from data import Database, DatabaseConnection
from data.persistence import DataPersistenceManager
from data.market_data import ExchangeManager
from schedulers import BotScheduler
from notifications import TelegramBot

# Optional imports (Twitter scraper)
try:
    from data.twitter_scraper import TokenHarvester
    TWITTER_AVAILABLE = True
except ImportError:
    TWITTER_AVAILABLE = False

logger = None
bot_config = None
database = None
db_connection = None
scheduler = None
telegram_bot = None
token_harvester = None
persistence_manager = None
exchange_manager = None

# Graceful shutdown flags
shutdown_event = False


def setup_signal_handlers():
    """Register signal handlers for graceful shutdown."""
    global shutdown_event
    
    def signal_handler(signum, frame):
        global shutdown_event
        shutdown_event = True
        signal_name = "SIGTERM" if signum == signal.SIGTERM else "SIGINT"
        logger.warning(f"Received {signal_name}, initiating graceful shutdown...")
    
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    logger.debug("Signal handlers registered for SIGTERM and SIGINT")


def load_config(log_level: Optional[str] = None) -> BotConfig:
    """Load and validate bot configuration."""
    logger.info("Loading configuration...")
    config = BotConfig()
    
    # Override log level if provided
    if log_level:
        config.LOG_LEVEL = log_level
        logger.info(f"Log level overridden to: {log_level}")
    
    # Validate critical settings
    if not config.TELEGRAM_BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN not configured - notifications disabled")
    
    if not config.ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not configured - AI analysis disabled")
    
    logger.info("Configuration loaded successfully")
    return config


def initialize_database() -> tuple[Database, DatabaseConnection]:
    """Initialize SQLite database with schema."""
    logger.info("Initializing database...")
    
    db_conn = DatabaseConnection(bot_config.DATABASE_URL)
    db = Database(db_conn)
    
    try:
        db.init_db()
        logger.info("Database initialized successfully")
        return db, db_conn
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise


def initialize_postgresql_if_needed() -> bool:
    """
    Initialize PostgreSQL database for Twitter scraper if needed.
    
    Returns:
        bool: True if PostgreSQL was initialized or not needed, False on error.
    """
    if not bot_config.ENABLE_TWITTER_SCRAPER:
        logger.debug("Twitter scraper disabled, skipping PostgreSQL initialization")
        return True
    
    try:
        logger.info("Initializing PostgreSQL for Twitter scraper...")
        # This would be implemented in twitter_scraper module
        # For now, just log that we would initialize it
        logger.debug("PostgreSQL initialization would happen here")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize PostgreSQL: {e}")
        return False


def backfill_historical_data(days: int = 30) -> bool:
    """
    Backfill historical OHLCV data from exchanges.
    
    Args:
        days: Number of days of historical data to fetch
        
    Returns:
        bool: True if successful, False otherwise
    """
    logger.info(f"Backfilling {days} days of historical data...")
    
    try:
        symbols = get_non_stablecoin_symbols()
        logger.info(f"Backfilling data for {len(symbols)} symbols")
        
        persistence_manager = DataPersistenceManager(database)
        since = int((datetime.now() - timedelta(days=days)).timestamp() * 1000)
        
        for i, symbol in enumerate(symbols, 1):
            try:
                logger.debug(f"Backfilling {symbol} ({i}/{len(symbols)})")
                persistence_manager.sync_candles(symbol, since=since)
            except Exception as e:
                logger.warning(f"Failed to backfill {symbol}: {e}")
                continue
        
        logger.info(f"Backfill completed for {len(symbols)} symbols")
        return True
        
    except Exception as e:
        logger.error(f"Backfill failed: {e}")
        return False


def start_exchange_manager():
    """Initialize and return ExchangeManager."""
    logger.info("Initializing exchange manager...")
    try:
        global exchange_manager
        exchange_manager = ExchangeManager(bot_config)
        logger.info("Exchange manager initialized successfully")
        return exchange_manager
    except Exception as e:
        logger.error(f"Failed to initialize exchange manager: {e}")
        raise


def start_telegram_bot() -> Optional[TelegramBot]:
    """Initialize and return Telegram bot if configured."""
    if not bot_config.TELEGRAM_BOT_TOKEN:
        logger.debug("Telegram bot not configured")
        return None
    
    try:
        logger.info("Starting Telegram bot...")
        global telegram_bot
        telegram_bot = TelegramBot(bot_config)
        logger.info("Telegram bot started successfully")
        return telegram_bot
    except Exception as e:
        logger.warning(f"Failed to start Telegram bot: {e}")
        return None


def start_token_harvester() -> Optional[TokenHarvester]:
    """Initialize and start TokenHarvester for Twitter scraping."""
    if not bot_config.ENABLE_TWITTER_SCRAPER:
        logger.debug("Twitter scraper disabled")
        return None
    
    if not TWITTER_AVAILABLE:
        logger.warning("Twitter scraper module not available (dependencies not installed)")
        return None
    
    try:
        logger.info("Starting TokenHarvester...")
        global token_harvester
        token_harvester = TokenHarvester(bot_config)
        token_harvester.start()
        logger.info("TokenHarvester started successfully")
        return token_harvester
    except Exception as e:
        logger.error(f"Failed to start TokenHarvester: {e}")
        return None


def start_scheduler() -> BotScheduler:
    """Initialize and start the main bot scheduler."""
    logger.info("Starting BotScheduler with all jobs...")
    
    try:
        global scheduler
        scheduler = BotScheduler(
            bot_config=bot_config,
            database=database,
            db_connection=db_connection,
            telegram_bot=telegram_bot,
            exchange_manager=exchange_manager,
        )
        scheduler.start()
        logger.info("BotScheduler started successfully")
        return scheduler
    except Exception as e:
        logger.error(f"Failed to start scheduler: {e}")
        raise


def check_scheduler_health() -> dict:
    """
    Check the health of all running schedulers.
    
    Returns:
        dict: Health status information
    """
    health_status = {
        "timestamp": datetime.now().isoformat(),
        "bot_scheduler": None,
        "token_harvester": None,
    }
    
    if scheduler:
        try:
            running = scheduler.is_running()
            job_count = len(scheduler.get_jobs()) if hasattr(scheduler, "get_jobs") else 0
            health_status["bot_scheduler"] = {
                "running": running,
                "job_count": job_count,
                "status": "OK" if running else "STOPPED",
            }
        except Exception as e:
            health_status["bot_scheduler"] = {"status": "ERROR", "error": str(e)}
    
    if token_harvester:
        try:
            is_alive = token_harvester.is_alive() if hasattr(token_harvester, "is_alive") else False
            health_status["token_harvester"] = {
                "running": is_alive,
                "status": "OK" if is_alive else "STOPPED",
            }
        except Exception as e:
            health_status["token_harvester"] = {"status": "ERROR", "error": str(e)}
    
    return health_status


def print_status():
    """Print current bot status."""
    health = check_scheduler_health()
    print("\n" + "=" * 60)
    print(f"Bot Status - {health['timestamp']}")
    print("=" * 60)
    
    if health["bot_scheduler"]:
        bs = health["bot_scheduler"]
        print(f"Main Scheduler: {bs.get('status', 'UNKNOWN')}")
        if "job_count" in bs:
            print(f"  - Active jobs: {bs['job_count']}")
    
    if health["token_harvester"]:
        th = health["token_harvester"]
        print(f"TokenHarvester: {th.get('status', 'UNKNOWN')}")
    
    print("=" * 60 + "\n")


def monitor_health(interval: int = 300):
    """
    Monitor bot health and log status periodically.
    
    Args:
        interval: Monitoring interval in seconds (default: 5 minutes)
    """
    global shutdown_event
    
    logger.info(f"Starting health monitoring (interval: {interval}s)")
    
    while not shutdown_event:
        try:
            time.sleep(interval)
            
            if shutdown_event:
                break
            
            health = check_scheduler_health()
            
            # Log health status
            if health["bot_scheduler"]:
                bs = health["bot_scheduler"]
                logger.info(
                    f"Scheduler health: {bs.get('status')} "
                    f"(jobs: {bs.get('job_count', '?')})"
                )
            
            if health["token_harvester"]:
                th = health["token_harvester"]
                logger.info(f"TokenHarvester health: {th.get('status')}")
            
            # Print visual status update
            print_status()
            
        except Exception as e:
            logger.error(f"Health monitoring error: {e}")


def graceful_shutdown():
    """Perform graceful shutdown of all components."""
    global shutdown_event, scheduler, token_harvester, telegram_bot, database, db_connection
    
    logger.info("Starting graceful shutdown sequence...")
    
    # Stop scheduler
    if scheduler:
        try:
            logger.info("Stopping BotScheduler...")
            scheduler.stop()
            logger.info("BotScheduler stopped")
        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}")
    
    # Stop TokenHarvester
    if token_harvester:
        try:
            logger.info("Stopping TokenHarvester...")
            if hasattr(token_harvester, "stop"):
                token_harvester.stop()
            logger.info("TokenHarvester stopped")
        except Exception as e:
            logger.error(f"Error stopping TokenHarvester: {e}")
    
    # Close database connections
    if db_connection:
        try:
            logger.info("Closing database connections...")
            db_connection.close()
            logger.info("Database connections closed")
        except Exception as e:
            logger.error(f"Error closing database: {e}")
    
    if database:
        try:
            database.close()
        except Exception as e:
            logger.error(f"Error closing database: {e}")
    
    logger.info("Graceful shutdown completed")


def main():
    """Main entry point for the crypto trading bot."""
    global logger, bot_config, database, db_connection, shutdown_event
    
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Crypto Trading Bot - Main Entry Point",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/run_bot.py                    # Normal operation
  python scripts/run_bot.py --init-db          # Initialize DB and exit
  python scripts/run_bot.py --backfill-days 7  # Backfill 7 days of data
  python scripts/run_bot.py --no-twitter       # Skip Twitter scraper
  python scripts/run_bot.py --log-level DEBUG  # Override log level
  python scripts/run_bot.py --dry-run          # Initialize but don't start
        """,
    )
    
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize database and exit",
    )
    parser.add_argument(
        "--backfill-days",
        type=int,
        default=0,
        metavar="N",
        help="Backfill N days of historical data before starting (default: 0)",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Override log level (default: from config)",
    )
    parser.add_argument(
        "--no-twitter",
        action="store_true",
        help="Skip Twitter scraper initialization",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Initialize but don't start schedulers",
    )
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging()
    logger = get_logger("bot")
    
    logger.info("=" * 60)
    logger.info("Crypto Trading Bot - Starting")
    logger.info("=" * 60)
    
    try:
        # Load configuration
        bot_config = load_config(log_level=args.log_level)
        
        # Override Twitter setting if requested
        if args.no_twitter:
            bot_config.ENABLE_TWITTER_SCRAPER = False
            logger.info("Twitter scraper disabled via command-line argument")
        
        # Initialize database
        database, db_connection = initialize_database()
        
        # Handle --init-db flag
        if args.init_db:
            logger.info("Database initialization complete (--init-db requested)")
            return 0
        
        # Setup signal handlers
        setup_signal_handlers()
        
        # Initialize PostgreSQL if needed
        if bot_config.ENABLE_TWITTER_SCRAPER:
            if not initialize_postgresql_if_needed():
                logger.warning("PostgreSQL initialization failed, continuing without Twitter scraper")
                bot_config.ENABLE_TWITTER_SCRAPER = False
        
        # Backfill historical data if requested
        if args.backfill_days > 0:
            persistence_manager = DataPersistenceManager(database)
            if not backfill_historical_data(days=args.backfill_days):
                logger.warning("Historical data backfill failed, continuing with existing data")
        
        # Initialize exchange manager
        exchange_manager = start_exchange_manager()
        
        # Initialize Telegram bot
        telegram_bot = start_telegram_bot()
        
        # Initialize TokenHarvester (Twitter scraper)
        if bot_config.ENABLE_TWITTER_SCRAPER:
            token_harvester = start_token_harvester()
        
        # Start main scheduler
        scheduler = start_scheduler()
        
        # Handle --dry-run flag
        if args.dry_run:
            logger.info("Dry-run complete - initialization successful, not starting monitoring")
            graceful_shutdown()
            return 0
        
        # Print initial status
        logger.info("Bot initialization complete - starting health monitoring")
        print_status()
        
        # Start health monitoring loop (blocks until shutdown)
        try:
            monitor_health(interval=300)  # 5 minute intervals
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt")
        
        # Graceful shutdown
        graceful_shutdown()
        logger.info("Bot shutdown complete")
        return 0
        
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
        graceful_shutdown()
        return 130  # Standard exit code for SIGINT
        
    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        graceful_shutdown()
        return 1


if __name__ == "__main__":
    sys.exit(main())
