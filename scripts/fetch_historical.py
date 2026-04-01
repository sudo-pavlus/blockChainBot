#!/usr/bin/env python3
"""
Historical Data Backfill Script for Crypto Trading Bot.

Fetches historical OHLCV data for specified cryptocurrencies and timeframes,
populating the database with historical candle data for technical analysis.

Usage:
    python scripts/fetch_historical.py --days 90
    python scripts/fetch_historical.py --days 30 --symbols BTC,ETH --timeframes 1h,4h,1d
    python scripts/fetch_historical.py --days 7 --exchange binance --symbols BTC
"""

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# Add parent directory to path to import modules from root
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from data.persistence import DataPersistenceManager
from config import get_non_stablecoin_symbols, BotConfig, get_logger, setup_logging


# Setup logging
setup_logging()
logger = get_logger(__name__)


class ProgressTracker:
    """Tracks progress of backfill operations with estimated time remaining."""
    
    def __init__(self, total_items: int):
        """
        Initialize progress tracker.
        
        Args:
            total_items: Total number of symbol/timeframe combinations to process
        """
        self.total_items = total_items
        self.completed_items = 0
        self.start_time = time.time()
        self.failed_items = []
    
    def update(self, symbol: str, timeframe: str, candles_fetched: int, success: bool = True):
        """
        Update progress with completed item.
        
        Args:
            symbol: Symbol that was processed
            timeframe: Timeframe that was processed
            candles_fetched: Number of candles fetched
            success: Whether the operation succeeded
        """
        self.completed_items += 1
        if not success:
            self.failed_items.append((symbol, timeframe))
        
        self._display_progress(symbol, timeframe, candles_fetched, success)
    
    def _display_progress(
        self,
        symbol: str,
        timeframe: str,
        candles_fetched: int,
        success: bool
    ):
        """Display progress bar and statistics."""
        elapsed = time.time() - self.start_time
        
        # Calculate progress percentage
        percentage = (self.completed_items / self.total_items) * 100
        
        # Estimate time remaining
        if self.completed_items > 0:
            rate = self.completed_items / elapsed
            remaining_items = self.total_items - self.completed_items
            eta_seconds = remaining_items / rate if rate > 0 else 0
            eta_str = self._format_time(eta_seconds)
        else:
            eta_str = "calculating..."
        
        # Format status
        status = "✓" if success else "✗"
        candle_str = f"{candles_fetched} candles" if success else "FAILED"
        
        # Display progress
        elapsed_str = self._format_time(elapsed)
        print(
            f"[{self.completed_items:3d}/{self.total_items}] {percentage:5.1f}% | "
            f"{status} {symbol:6s} {timeframe:4s} | {candle_str:>15s} | "
            f"Elapsed: {elapsed_str:8s} | ETA: {eta_str:8s}"
        )
    
    @staticmethod
    def _format_time(seconds: float) -> str:
        """Format seconds as HH:MM:SS."""
        if seconds < 0:
            return "00:00:00"
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    
    def print_summary(self, total_candles: int):
        """
        Print final summary report.
        
        Args:
            total_candles: Total candles fetched across all operations
        """
        elapsed = time.time() - self.start_time
        success_count = self.completed_items - len(self.failed_items)
        
        print("\n" + "=" * 80)
        print("BACKFILL COMPLETE - SUMMARY REPORT")
        print("=" * 80)
        print(f"Total Time:           {self._format_time(elapsed)}")
        print(f"Total Items:          {self.completed_items}/{self.total_items}")
        print(f"  Successful:         {success_count}")
        print(f"  Failed:             {len(self.failed_items)}")
        print(f"Total Candles:        {total_candles:,}")
        
        if self.failed_items:
            print(f"\nFailed Items ({len(self.failed_items)}):")
            for symbol, timeframe in self.failed_items:
                print(f"  - {symbol} {timeframe}")
        
        print("=" * 80 + "\n")


class HistoricalBackfillScript:
    """Main script for historical data backfill."""
    
    def __init__(self):
        """Initialize the backfill script."""
        self.persistence_manager = DataPersistenceManager()
        self.total_candles = 0
    
    def run(
        self,
        days: int,
        symbols: Optional[List[str]] = None,
        timeframes: Optional[List[str]] = None,
        exchange: str = "binance",
        max_retries: int = 2
    ) -> bool:
        """
        Execute the historical data backfill.
        
        Args:
            days: Number of days of historical data to backfill
            symbols: List of symbols to backfill, or None for all non-stablecoins
            timeframes: List of timeframes to backfill, or None for all configured
            exchange: Exchange to fetch from (default: binance)
            max_retries: Maximum retries per failed symbol/timeframe
        
        Returns:
            True if completed successfully, False if there were failures
        """
        # Validate arguments
        if days <= 0:
            logger.error("Days must be a positive integer")
            return False
        
        # Set defaults
        if symbols is None:
            symbols = get_non_stablecoin_symbols()
        else:
            symbols = [s.upper() for s in symbols]
        
        if timeframes is None:
            timeframes = BotConfig.TIMEFRAMES
        
        if not symbols:
            logger.error("No symbols to backfill")
            return False
        
        if not timeframes:
            logger.error("No timeframes to backfill")
            return False
        
        logger.info("=" * 80)
        logger.info("HISTORICAL DATA BACKFILL")
        logger.info("=" * 80)
        logger.info(f"Exchange:       {exchange}")
        logger.info(f"Days:           {days}")
        logger.info(f"Symbols:        {len(symbols)} ({', '.join(symbols[:5])}{'...' if len(symbols) > 5 else ''})")
        logger.info(f"Timeframes:     {len(timeframes)} ({', '.join(timeframes)})")
        logger.info("=" * 80 + "\n")
        
        # Set exchange on persistence manager
        self.persistence_manager.exchange = exchange
        
        # Calculate total items and initialize progress tracker
        total_items = len(symbols) * len(timeframes)
        progress = ProgressTracker(total_items)
        
        # Attempt backfill with retry logic
        failed_combinations = []
        
        for symbol in symbols:
            for timeframe in timeframes:
                success = False
                candles_fetched = 0
                
                # Retry logic
                for attempt in range(1, max_retries + 1):
                    try:
                        logger.debug(
                            f"Fetching {symbol} {timeframe} "
                            f"(attempt {attempt}/{max_retries})"
                        )
                        
                        # Fetch and store candles
                        inserted = self.persistence_manager.candle_fetcher.fetch_and_store(
                            symbol=symbol,
                            timeframe=timeframe,
                            limit=1000,
                            exchange=exchange
                        )
                        
                        if inserted >= 0:
                            candles_fetched = inserted
                            self.total_candles += inserted
                            success = True
                            break
                        else:
                            logger.warning(
                                f"Negative result for {symbol} {timeframe}: {inserted}"
                            )
                    
                    except Exception as e:
                        logger.warning(
                            f"Attempt {attempt} failed for {symbol} {timeframe}: {e}"
                        )
                        if attempt == max_retries:
                            logger.error(
                                f"Max retries reached for {symbol} {timeframe}"
                            )
                            failed_combinations.append((symbol, timeframe, str(e)))
                    
                    # Small delay between retries
                    if attempt < max_retries and not success:
                        time.sleep(1)
                
                # Update progress
                progress.update(symbol, timeframe, candles_fetched, success)
        
        # Print summary
        progress.print_summary(self.total_candles)
        
        # Report any failures
        if failed_combinations:
            logger.error(f"\n{len(failed_combinations)} combinations failed:")
            for symbol, timeframe, error in failed_combinations:
                logger.error(f"  {symbol} {timeframe}: {error}")
            return False
        
        return True


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Fetch and store historical OHLCV candle data for cryptocurrency trading analysis.\n"
            "Populates the database with historical data for technical analysis and backtesting."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/fetch_historical.py\n"
            "    (Backfills 90 days for all non-stablecoin symbols, all timeframes, Binance)\n"
            "\n"
            "  python scripts/fetch_historical.py --days 30 --symbols BTC,ETH\n"
            "    (Backfills 30 days for BTC and ETH, all timeframes)\n"
            "\n"
            "  python scripts/fetch_historical.py --days 7 --symbols BTC --timeframes 1h,4h,1d\n"
            "    (Backfills 7 days for BTC on hourly, 4-hour, and daily timeframes)\n"
        )
    )
    
    parser.add_argument(
        "--days",
        type=int,
        default=90,
        help="Number of days of historical data to backfill (default: 90)"
    )
    
    parser.add_argument(
        "--symbols",
        type=str,
        help=(
            "Comma-separated list of symbols to backfill (e.g., BTC,ETH,SOL). "
            "If omitted, backfills all non-stablecoin symbols."
        )
    )
    
    parser.add_argument(
        "--timeframes",
        type=str,
        help=(
            "Comma-separated list of timeframes to backfill. "
            "Available: 1m, 5m, 15m, 1h, 4h, 1d. "
            "If omitted, backfills all configured timeframes."
        )
    )
    
    parser.add_argument(
        "--exchange",
        type=str,
        default="binance",
        help="Exchange to fetch data from (default: binance)"
    )
    
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Maximum retries per failed symbol/timeframe combination (default: 2)"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    return parser.parse_args()


def main():
    """Main entry point for the script."""
    try:
        # Parse arguments
        args = parse_arguments()
        
        # Configure logging verbosity
        if args.verbose:
            logging.getLogger().setLevel(logging.DEBUG)
            logger.info("Verbose logging enabled")
        
        # Parse optional comma-separated arguments
        symbols = None
        if args.symbols:
            symbols = [s.strip().upper() for s in args.symbols.split(",")]
        
        timeframes = None
        if args.timeframes:
            timeframes = [t.strip() for t in args.timeframes.split(",")]
            # Validate timeframes
            valid_timeframes = BotConfig.TIMEFRAMES
            invalid = [t for t in timeframes if t not in valid_timeframes]
            if invalid:
                logger.error(f"Invalid timeframes: {invalid}")
                logger.error(f"Valid timeframes: {valid_timeframes}")
                return 1
        
        # Create and run backfill script
        script = HistoricalBackfillScript()
        success = script.run(
            days=args.days,
            symbols=symbols,
            timeframes=timeframes,
            exchange=args.exchange,
            max_retries=args.retries
        )
        
        return 0 if success else 1
    
    except KeyboardInterrupt:
        print("\n\nBackfill interrupted by user")
        return 130
    
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
