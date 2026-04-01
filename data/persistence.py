"""
Data Persistence Manager for Crypto Trading Bot.
Orchestrates candle storage, gap detection, and continuous data synchronization.
"""

import logging
import time
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from threading import Thread
import signal

from data.candle_fetcher import CandleFetcher, get_candle_fetcher
from data.database import Database, get_connection
from config import BotConfig, get_non_stablecoin_symbols

logger = logging.getLogger(__name__)


class DataPersistenceManager:
    """
    Orchestrates candle data storage, gap detection, and continuous synchronization.
    Manages the flow of data from exchange fetchers to persistent storage.
    """
    
    def __init__(self, candle_fetcher: Optional[CandleFetcher] = None):
        """
        Initialize the DataPersistenceManager.
        
        Args:
            candle_fetcher: CandleFetcher instance (creates new if None)
        """
        self.candle_fetcher = candle_fetcher or get_candle_fetcher()
        self.database = Database()
        self.exchange = "binance"  # Primary exchange
        self.is_syncing = False
        self.sync_thread: Optional[Thread] = None
        logger.info("DataPersistenceManager initialized")
    
    # =====================================================================
    # Main synchronization methods
    # =====================================================================
    
    def sync_all_data(self, limit: int = 1000) -> Dict[str, Dict[str, int]]:
        """
        Full synchronization of all tracked symbols across all timeframes.
        Fetches fresh candle data for all symbol/timeframe combinations.
        
        Args:
            limit: Number of candles to fetch per symbol/timeframe (default 1000)
        
        Returns:
            Nested dictionary: symbol -> timeframe -> candles_inserted
        """
        logger.info("Starting full data synchronization for all symbols and timeframes")
        
        if self.is_syncing:
            logger.warning("Sync already in progress, skipping request")
            return {}
        
        self.is_syncing = True
        start_time = time.time()
        
        try:
            # Use candle_fetcher's update_live_data which syncs all symbols/timeframes
            results = self.candle_fetcher.update_live_data(
                exchange=self.exchange,
                limit=limit
            )
            
            elapsed = time.time() - start_time
            total_inserted = sum(
                sum(tf_candles.values() for tf_candles in symbol_data.values() 
                    if isinstance(symbol_data.get(tf) or symbol_data, dict))
                for symbol_data in results.values()
                if isinstance(symbol_data, dict)
            )
            
            logger.info(f"Full sync complete in {elapsed:.2f}s: {total_inserted} candles inserted")
            return results
        finally:
            self.is_syncing = False
    
    def sync_symbol(
        self,
        symbol: str,
        timeframes: Optional[List[str]] = None,
        limit: int = 1000
    ) -> Dict[str, int]:
        """
        Synchronize data for a specific symbol across selected timeframes.
        
        Args:
            symbol: Trading symbol (e.g., 'BTC')
            timeframes: List of timeframes to sync (default: all from BotConfig)
            limit: Number of candles per timeframe (default 1000)
        
        Returns:
            Dictionary: timeframe -> candles_inserted
        """
        if timeframes is None:
            timeframes = BotConfig.TIMEFRAMES
        
        logger.info(f"Syncing symbol {symbol} across {len(timeframes)} timeframe(s)")
        
        results = {}
        for timeframe in timeframes:
            try:
                inserted = self.candle_fetcher.fetch_and_store(
                    symbol=symbol,
                    timeframe=timeframe,
                    limit=limit,
                    exchange=self.exchange
                )
                results[timeframe] = inserted
                logger.debug(f"Synced {symbol} {timeframe}: {inserted} new candles")
            except Exception as e:
                logger.error(f"Error syncing {symbol} {timeframe}: {e}")
                results[timeframe] = -1
        
        return results
    
    def backfill_historical(
        self,
        days: int = 90,
        limit: int = 1000
    ) -> Dict[str, Dict[str, int]]:
        """
        Populate historical data for all symbols across all timeframes.
        Fetches older candle data to build a substantial history.
        
        Args:
            days: Number of days of historical data to backfill (default 90)
            limit: Number of candles per fetch (default 1000)
        
        Returns:
            Nested dictionary: symbol -> timeframe -> candles_inserted
        """
        logger.info(f"Starting historical backfill for {days} days with limit {limit}")
        
        symbols = get_non_stablecoin_symbols()
        results = {}
        start_time = time.time()
        total_inserted = 0
        
        for i, symbol in enumerate(symbols):
            results[symbol] = {}
            logger.info(f"Backfilling {symbol} ({i+1}/{len(symbols)})")
            
            for timeframe in BotConfig.TIMEFRAMES:
                try:
                    # Fetch multiple batches to cover the historical period
                    inserted = self.candle_fetcher.fetch_and_store(
                        symbol=symbol,
                        timeframe=timeframe,
                        limit=limit,
                        exchange=self.exchange
                    )
                    results[symbol][timeframe] = inserted
                    total_inserted += inserted
                    
                    if inserted > 0:
                        logger.debug(f"Backfilled {symbol} {timeframe}: {inserted} candles")
                except Exception as e:
                    logger.error(f"Error backfilling {symbol} {timeframe}: {e}")
                    results[symbol][timeframe] = -1
        
        elapsed = time.time() - start_time
        logger.info(
            f"Backfill complete in {elapsed:.2f}s: {total_inserted} total candles inserted"
        )
        return results
    
    def continuous_sync(
        self,
        interval_seconds: int = 60,
        max_duration_seconds: Optional[int] = None
    ) -> None:
        """
        Background synchronization loop that runs continuously.
        Fetches fresh candle data at regular intervals.
        
        Args:
            interval_seconds: Time between sync operations (default 60)
            max_duration_seconds: Maximum runtime before stopping (default None = unlimited)
        
        Returns:
            None (runs in background thread)
        """
        logger.info(f"Starting continuous sync loop with {interval_seconds}s interval")
        
        self.is_syncing = True
        start_time = time.time()
        sync_count = 0
        
        try:
            while self.is_syncing:
                # Check max duration
                if max_duration_seconds and (time.time() - start_time) > max_duration_seconds:
                    logger.info(f"Max duration reached ({max_duration_seconds}s), stopping continuous sync")
                    break
                
                try:
                    sync_start = time.time()
                    results = self.candle_fetcher.update_live_data(
                        exchange=self.exchange,
                        limit=10  # Small limit for frequent updates
                    )
                    sync_duration = time.time() - sync_start
                    sync_count += 1
                    
                    # Count total inserted candles
                    total_inserted = 0
                    for symbol_data in results.values():
                        if isinstance(symbol_data, dict):
                            for tf_data in symbol_data.values():
                                if isinstance(tf_data, int) and tf_data >= 0:
                                    total_inserted += tf_data
                    
                    logger.info(
                        f"Sync {sync_count} complete in {sync_duration:.2f}s: "
                        f"{total_inserted} candles inserted"
                    )
                    
                except Exception as e:
                    logger.error(f"Error during continuous sync: {e}")
                
                # Wait for next interval
                remaining = interval_seconds - (time.time() - sync_start)
                if remaining > 0:
                    time.sleep(remaining)
        
        except KeyboardInterrupt:
            logger.info("Continuous sync interrupted by user")
        finally:
            self.is_syncing = False
            logger.info(f"Continuous sync stopped after {sync_count} cycles")
    
    # =====================================================================
    # Data status and monitoring
    # =====================================================================
    
    def get_data_status(self) -> Dict[str, Dict]:
        """
        Get current data status showing candle counts per symbol and timeframe.
        
        Returns:
            Dictionary with structure:
            {
                'summary': {
                    'total_candles': int,
                    'total_signals': int,
                    'total_alerts': int,
                    'symbols_with_data': int
                },
                'symbols': {
                    'BTC': {
                        '1h': {
                            'count': int,
                            'oldest': timestamp,
                            'newest': timestamp,
                            'gaps': int
                        },
                        '4h': {...},
                        ...
                    },
                    'ETH': {...},
                    ...
                }
            }
        """
        logger.debug("Computing data status report")
        
        # Get overall statistics
        db_stats = self.database.get_stats()
        
        # Build per-symbol, per-timeframe status
        symbols_data = {}
        symbols = get_non_stablecoin_symbols()
        
        for symbol in symbols:
            symbols_data[symbol] = {}
            
            for timeframe in BotConfig.TIMEFRAMES:
                try:
                    candles = self.database.get_candles(
                        symbol=symbol,
                        timeframe=timeframe,
                        limit=10000,  # Get all for analysis
                        exchange=self.exchange
                    )
                    
                    if candles:
                        # Candles are returned in DESC order
                        newest_ts = candles[0]['timestamp']
                        oldest_ts = candles[-1]['timestamp']
                        
                        # Detect gaps
                        gaps = self.candle_fetcher.detect_gaps(
                            symbol=symbol,
                            timeframe=timeframe,
                            exchange=self.exchange
                        )
                        
                        symbols_data[symbol][timeframe] = {
                            'count': len(candles),
                            'oldest': oldest_ts,
                            'newest': newest_ts,
                            'oldest_date': datetime.fromtimestamp(oldest_ts).isoformat(),
                            'newest_date': datetime.fromtimestamp(newest_ts).isoformat(),
                            'gaps': len(gaps),
                        }
                    else:
                        symbols_data[symbol][timeframe] = {
                            'count': 0,
                            'oldest': None,
                            'newest': None,
                            'oldest_date': None,
                            'newest_date': None,
                            'gaps': 0,
                        }
                
                except Exception as e:
                    logger.warning(f"Error getting status for {symbol} {timeframe}: {e}")
                    symbols_data[symbol][timeframe] = {'error': str(e)}
        
        # Filter to only symbols with data
        symbols_with_data = {
            sym: data for sym, data in symbols_data.items()
            if any(tf_data.get('count', 0) > 0 for tf_data in data.values())
        }
        
        return {
            'summary': {
                'total_candles': db_stats.get('candles', 0),
                'total_signals': db_stats.get('signals', 0),
                'total_alerts': db_stats.get('alerts', 0),
                'symbols_with_data': len(symbols_with_data),
                'timestamp': datetime.utcnow().isoformat(),
            },
            'symbols': symbols_with_data,
        }
    
    def validate_data_integrity(self) -> Dict[str, any]:
        """
        Validate data integrity by checking for gaps and corrupted data.
        
        Returns:
            Dictionary with integrity report:
            {
                'is_valid': bool,
                'total_gaps': int,
                'symbols_with_gaps': List[str],
                'issues': List[str],
                'gap_details': {
                    'BTC': {
                        '1h': [(gap_start, gap_end), ...],
                        ...
                    }
                }
            }
        """
        logger.info("Starting data integrity validation")
        
        issues = []
        all_gaps = {}
        symbols_with_gaps = set()
        total_gaps = 0
        
        symbols = get_non_stablecoin_symbols()
        
        for symbol in symbols:
            all_gaps[symbol] = {}
            
            for timeframe in BotConfig.TIMEFRAMES:
                try:
                    gaps = self.candle_fetcher.detect_gaps(
                        symbol=symbol,
                        timeframe=timeframe,
                        exchange=self.exchange
                    )
                    
                    if gaps:
                        all_gaps[symbol][timeframe] = gaps
                        symbols_with_gaps.add(symbol)
                        total_gaps += len(gaps)
                        logger.warning(
                            f"Integrity issue: {len(gaps)} gap(s) in {symbol} {timeframe}"
                        )
                
                except Exception as e:
                    issue = f"Error validating {symbol} {timeframe}: {e}"
                    issues.append(issue)
                    logger.error(issue)
        
        # Check database health
        if not self.database.health_check():
            issues.append("Database health check failed")
        
        # Remove symbols with no gaps from the report
        all_gaps = {k: v for k, v in all_gaps.items() if v}
        
        is_valid = len(issues) == 0 and total_gaps == 0
        
        return {
            'is_valid': is_valid,
            'total_gaps': total_gaps,
            'symbols_with_gaps': sorted(list(symbols_with_gaps)),
            'issues': issues,
            'gap_details': all_gaps,
            'timestamp': datetime.utcnow().isoformat(),
        }
    
    # =====================================================================
    # Gap detection and filling
    # =====================================================================
    
    def detect_and_fill_gaps(self, max_retries: int = 3) -> Dict[str, int]:
        """
        Detect gaps in all symbol/timeframe combinations and attempt to fill them.
        
        Args:
            max_retries: Maximum retry attempts per gap (default 3)
        
        Returns:
            Dictionary: gap_type -> total_candles_filled
        """
        logger.info(f"Starting gap detection and filling (max {max_retries} retries)")
        
        results = {'total_gaps_detected': 0, 'total_candles_filled': 0}
        symbols = get_non_stablecoin_symbols()
        
        for symbol in symbols:
            for timeframe in BotConfig.TIMEFRAMES:
                try:
                    gaps = self.candle_fetcher.detect_gaps(
                        symbol=symbol,
                        timeframe=timeframe,
                        exchange=self.exchange
                    )
                    
                    if gaps:
                        results['total_gaps_detected'] += len(gaps)
                        logger.info(
                            f"Found {len(gaps)} gap(s) in {symbol} {timeframe}, attempting to fill..."
                        )
                        
                        for retry in range(max_retries):
                            try:
                                filled = self.candle_fetcher.fill_gaps(
                                    symbol=symbol,
                                    timeframe=timeframe,
                                    exchange=self.exchange
                                )
                                results['total_candles_filled'] += filled
                                
                                if filled > 0:
                                    logger.info(
                                        f"Filled {filled} candles for {symbol} {timeframe} "
                                        f"(attempt {retry + 1}/{max_retries})"
                                    )
                                    break
                                elif retry < max_retries - 1:
                                    logger.debug(f"No candles filled, retrying...")
                            
                            except Exception as e:
                                logger.warning(
                                    f"Error filling gaps for {symbol} {timeframe} "
                                    f"(attempt {retry + 1}/{max_retries}): {e}"
                                )
                
                except Exception as e:
                    logger.error(f"Error detecting gaps for {symbol} {timeframe}: {e}")
        
        logger.info(
            f"Gap filling complete: {results['total_gaps_detected']} gaps detected, "
            f"{results['total_candles_filled']} candles filled"
        )
        return results
    
    # =====================================================================
    # Thread management for background operations
    # =====================================================================
    
    def start_continuous_sync_async(
        self,
        interval_seconds: int = 60,
        daemon: bool = True
    ) -> Thread:
        """
        Start continuous synchronization in a background thread.
        
        Args:
            interval_seconds: Sync interval in seconds (default 60)
            daemon: Whether thread should be daemon (default True)
        
        Returns:
            Thread object for the sync operation
        """
        if self.sync_thread and self.sync_thread.is_alive():
            logger.warning("Sync thread already running")
            return self.sync_thread
        
        self.sync_thread = Thread(
            target=self.continuous_sync,
            args=(interval_seconds,),
            daemon=daemon,
            name="DataPersistenceSyncThread"
        )
        self.sync_thread.start()
        logger.info(f"Started continuous sync thread with {interval_seconds}s interval")
        return self.sync_thread
    
    def stop_continuous_sync(self) -> bool:
        """
        Stop the background continuous sync thread.
        
        Returns:
            True if thread was stopped, False if no thread was running
        """
        if not self.sync_thread or not self.sync_thread.is_alive():
            logger.warning("No active sync thread to stop")
            return False
        
        logger.info("Stopping continuous sync thread...")
        self.is_syncing = False
        self.sync_thread.join(timeout=10)
        
        if self.sync_thread.is_alive():
            logger.warning("Sync thread did not stop within timeout")
            return False
        
        logger.info("Continuous sync thread stopped successfully")
        return True
    
    # =====================================================================
    # Utility methods
    # =====================================================================
    
    def get_latest_candle(
        self,
        symbol: str,
        timeframe: str
    ) -> Optional[Dict]:
        """
        Get the most recent candle for a symbol/timeframe.
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe
        
        Returns:
            Candle dictionary or None if not found
        """
        return self.candle_fetcher.get_latest_candle(
            symbol=symbol,
            timeframe=timeframe,
            exchange=self.exchange
        )
    
    def get_candles(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 100
    ) -> List[Dict]:
        """
        Get recent candles for a symbol/timeframe.
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe
            limit: Maximum number of candles to return
        
        Returns:
            List of candle dictionaries
        """
        return self.database.get_candles(
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
            exchange=self.exchange
        )
