"""
OHLCV Candle Fetcher for Crypto Trading Bot.
Fetches and persists candlestick data across exchanges, symbols, and timeframes.
"""

import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta

from data.market_data import ExchangeManager
from data.database import Database
from config import get_non_stablecoin_symbols, BotConfig

logger = logging.getLogger(__name__)


class CandleFetcher:
    """
    Fetches and persists OHLCV candlestick data for cryptocurrencies.
    Handles multiple exchanges, symbols, and timeframes with deduplication.
    """
    
    # Default exchange for fetching
    DEFAULT_EXCHANGE = "binance"
    
    # Maximum candles to fetch per request
    DEFAULT_LIMIT = 1000
    
    # Timeframes supported (from BotConfig)
    TIMEFRAMES = BotConfig.TIMEFRAMES
    
    def __init__(self, exchange_manager: Optional[ExchangeManager] = None):
        """
        Initialize the CandleFetcher.
        
        Args:
            exchange_manager: ExchangeManager instance (creates new if None)
        """
        self.exchange_manager = exchange_manager or ExchangeManager()
        self.database = Database()
        logger.info("CandleFetcher initialized")
    
    def fetch_and_store(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = DEFAULT_LIMIT,
        exchange: str = DEFAULT_EXCHANGE
    ) -> int:
        """
        Fetch candles for a symbol and timeframe, then persist to database.
        
        Args:
            symbol: Base symbol (e.g., 'BTC', 'ETH')
            timeframe: Candlestick timeframe (e.g., '1m', '5m', '1h', '1d')
            limit: Number of candles to fetch (default 1000)
            exchange: Exchange name (default 'binance')
        
        Returns:
            Number of candles inserted into database
        """
        if timeframe not in self.TIMEFRAMES:
            logger.warning(f"Unsupported timeframe: {timeframe}. Supported: {self.TIMEFRAMES}")
            return 0
        
        logger.info(f"Fetching {symbol} {timeframe} candles from {exchange}...")
        
        # Fetch from exchange
        ohlcv = self.exchange_manager.fetch_ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
            exchange=exchange
        )
        
        if not ohlcv:
            logger.warning(f"Failed to fetch candles for {symbol} {timeframe} from {exchange}")
            return 0
        
        # Convert to candle dictionaries for storage
        candles = self._convert_ohlcv_to_candles(
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            ohlcv=ohlcv
        )
        
        # Insert into database
        inserted = self.database.insert_candles(candles)
        logger.info(f"Stored {inserted} new candles for {symbol} {timeframe} from {exchange}")
        return inserted
    
    def fetch_all_symbols(
        self,
        timeframe: str = "1h",
        limit: int = DEFAULT_LIMIT,
        exchange: str = DEFAULT_EXCHANGE
    ) -> Dict[str, int]:
        """
        Fetch candles for all tracked non-stablecoin symbols at a specific timeframe.
        
        Args:
            timeframe: Candlestick timeframe (default '1h')
            limit: Number of candles per symbol (default 1000)
            exchange: Exchange name (default 'binance')
        
        Returns:
            Dictionary mapping symbol -> number of candles inserted
        """
        symbols = get_non_stablecoin_symbols()
        logger.info(f"Fetching {len(symbols)} symbols at {timeframe} timeframe from {exchange}")
        
        results = {}
        for symbol in symbols:
            try:
                inserted = self.fetch_and_store(
                    symbol=symbol,
                    timeframe=timeframe,
                    limit=limit,
                    exchange=exchange
                )
                results[symbol] = inserted
            except Exception as e:
                logger.error(f"Error fetching {symbol}: {e}")
                results[symbol] = -1  # Error indicator
        
        successful = sum(1 for v in results.values() if v >= 0)
        logger.info(f"Completed fetching {successful}/{len(symbols)} symbols at {timeframe}")
        return results
    
    def fetch_all_timeframes(
        self,
        symbol: str,
        limit: int = DEFAULT_LIMIT,
        exchange: str = DEFAULT_EXCHANGE
    ) -> Dict[str, int]:
        """
        Fetch candles for a symbol across all supported timeframes.
        
        Args:
            symbol: Base symbol (e.g., 'BTC')
            limit: Number of candles per timeframe (default 1000)
            exchange: Exchange name (default 'binance')
        
        Returns:
            Dictionary mapping timeframe -> number of candles inserted
        """
        logger.info(f"Fetching {symbol} across {len(self.TIMEFRAMES)} timeframes from {exchange}")
        
        results = {}
        for timeframe in self.TIMEFRAMES:
            try:
                inserted = self.fetch_and_store(
                    symbol=symbol,
                    timeframe=timeframe,
                    limit=limit,
                    exchange=exchange
                )
                results[timeframe] = inserted
            except Exception as e:
                logger.error(f"Error fetching {symbol} at {timeframe}: {e}")
                results[timeframe] = -1  # Error indicator
        
        successful = sum(1 for v in results.values() if v >= 0)
        logger.info(f"Completed fetching {symbol} across {successful}/{len(self.TIMEFRAMES)} timeframes")
        return results
    
    def update_live_data(
        self,
        exchange: str = DEFAULT_EXCHANGE,
        limit: int = 10
    ) -> Dict[str, Dict[str, int]]:
        """
        Update latest candles for all tracked symbols across all timeframes.
        This fetches a small number of recent candles for each combination.
        
        Args:
            exchange: Exchange name (default 'binance')
            limit: Number of recent candles to fetch per symbol/timeframe (default 10)
        
        Returns:
            Nested dictionary: symbol -> timeframe -> candles_inserted
        """
        symbols = get_non_stablecoin_symbols()
        logger.info(f"Updating live data for {len(symbols)} symbols across {len(self.TIMEFRAMES)} timeframes")
        
        results = {}
        total_inserted = 0
        
        for symbol in symbols:
            results[symbol] = {}
            for timeframe in self.TIMEFRAMES:
                try:
                    inserted = self.fetch_and_store(
                        symbol=symbol,
                        timeframe=timeframe,
                        limit=limit,
                        exchange=exchange
                    )
                    results[symbol][timeframe] = inserted
                    total_inserted += inserted
                except Exception as e:
                    logger.error(f"Error updating {symbol} at {timeframe}: {e}")
                    results[symbol][timeframe] = -1
        
        logger.info(f"Live data update complete: {total_inserted} new candles inserted")
        return results
    
    def detect_gaps(
        self,
        symbol: str,
        timeframe: str,
        exchange: str = DEFAULT_EXCHANGE
    ) -> List[Tuple[int, int]]:
        """
        Detect missing candles in the database for a symbol/timeframe.
        
        Args:
            symbol: Base symbol (e.g., 'BTC')
            timeframe: Candlestick timeframe (e.g., '1h')
            exchange: Exchange name (default 'binance')
        
        Returns:
            List of (start_timestamp, end_timestamp) tuples for missing candles
        """
        # Get all candles for this symbol/timeframe from database
        candles = self.database.get_candles(
            symbol=symbol,
            timeframe=timeframe,
            limit=10000,  # Get all available
            exchange=exchange
        )
        
        if len(candles) < 2:
            logger.debug(f"Insufficient candles for gap detection: {symbol} {timeframe}")
            return []
        
        # Get timeframe duration in seconds
        timeframe_seconds = self._timeframe_to_seconds(timeframe)
        if not timeframe_seconds:
            logger.warning(f"Unknown timeframe: {timeframe}")
            return []
        
        # Sort candles by timestamp (descending from database)
        sorted_candles = sorted(candles, key=lambda x: x['timestamp'])
        
        # Find gaps between consecutive candles
        gaps = []
        for i in range(len(sorted_candles) - 1):
            current_ts = sorted_candles[i]['timestamp']
            next_ts = sorted_candles[i + 1]['timestamp']
            expected_next_ts = current_ts + timeframe_seconds
            
            if next_ts != expected_next_ts:
                # Gap found
                gap_start = current_ts + timeframe_seconds
                gap_end = next_ts - timeframe_seconds
                gaps.append((gap_start, gap_end))
                logger.warning(
                    f"Gap detected for {symbol} {timeframe}: "
                    f"{datetime.fromtimestamp(gap_start)} to {datetime.fromtimestamp(gap_end)}"
                )
        
        return gaps
    
    def fill_gaps(
        self,
        symbol: str,
        timeframe: str,
        exchange: str = DEFAULT_EXCHANGE
    ) -> int:
        """
        Attempt to fill detected gaps for a symbol/timeframe.
        
        Args:
            symbol: Base symbol (e.g., 'BTC')
            timeframe: Candlestick timeframe (e.g., '1h')
            exchange: Exchange name (default 'binance')
        
        Returns:
            Total number of candles inserted while filling gaps
        """
        gaps = self.detect_gaps(symbol, timeframe, exchange)
        
        if not gaps:
            logger.info(f"No gaps detected for {symbol} {timeframe}")
            return 0
        
        logger.info(f"Filling {len(gaps)} gap(s) for {symbol} {timeframe}")
        total_inserted = 0
        
        for gap_start, gap_end in gaps:
            # Fetch candles for the gap period
            inserted = self.fetch_and_store(
                symbol=symbol,
                timeframe=timeframe,
                limit=1000,  # Should be enough for most gaps
                exchange=exchange
            )
            total_inserted += inserted
        
        logger.info(f"Filled gaps for {symbol} {timeframe}: {total_inserted} candles inserted")
        return total_inserted
    
    def get_latest_candle(
        self,
        symbol: str,
        timeframe: str,
        exchange: str = DEFAULT_EXCHANGE
    ) -> Optional[Dict]:
        """
        Get the most recent candle for a symbol/timeframe.
        
        Args:
            symbol: Base symbol (e.g., 'BTC')
            timeframe: Candlestick timeframe (e.g., '1h')
            exchange: Exchange name (default 'binance')
        
        Returns:
            Latest candle dictionary or None if not found
        """
        candles = self.database.get_candles(
            symbol=symbol,
            timeframe=timeframe,
            limit=1,
            exchange=exchange
        )
        
        return candles[0] if candles else None
    
    @staticmethod
    def _convert_ohlcv_to_candles(
        symbol: str,
        exchange: str,
        timeframe: str,
        ohlcv: List[List]
    ) -> List[Dict]:
        """
        Convert CCXT OHLCV format to candle dictionaries for database storage.
        
        Args:
            symbol: Base symbol
            exchange: Exchange name
            timeframe: Timeframe
            ohlcv: List of [timestamp, open, high, low, close, volume] lists
        
        Returns:
            List of candle dictionaries
        """
        candles = []
        for candle in ohlcv:
            timestamp, open_price, high, low, close, volume = candle
            
            candles.append({
                'symbol': symbol,
                'exchange': exchange,
                'timeframe': timeframe,
                'timestamp': int(timestamp),
                'open': float(open_price),
                'high': float(high),
                'low': float(low),
                'close': float(close),
                'volume': float(volume)
            })
        
        return candles
    
    @staticmethod
    def _timeframe_to_seconds(timeframe: str) -> Optional[int]:
        """
        Convert timeframe string to seconds.
        
        Args:
            timeframe: Timeframe string (e.g., '1m', '5m', '1h', '1d')
        
        Returns:
            Number of seconds or None if unknown format
        """
        mapping = {
            '1m': 60,
            '5m': 300,
            '15m': 900,
            '1h': 3600,
            '4h': 14400,
            '1d': 86400,
        }
        return mapping.get(timeframe)


# Global instance for convenience
_candle_fetcher: Optional[CandleFetcher] = None


def get_candle_fetcher() -> CandleFetcher:
    """
    Get or create the global CandleFetcher instance.
    
    Returns:
        CandleFetcher instance
    """
    global _candle_fetcher
    if _candle_fetcher is None:
        _candle_fetcher = CandleFetcher()
    return _candle_fetcher
