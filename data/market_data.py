"""
CCXT Exchange Integration for Crypto Trading Bot.
Provides unified access to market data across multiple exchanges (Binance, Coinbase, Kraken).
"""

import asyncio
import logging
import ccxt
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from time import sleep

from config import ExchangeConfig, get_exchange_symbol, get_non_stablecoin_symbols

logger = logging.getLogger(__name__)


class ExchangeManager:
    """
    Manages connections to multiple crypto exchanges via CCXT.
    Handles initialization, rate limiting, and error recovery.
    """
    
    # Supported exchanges
    SUPPORTED_EXCHANGES = ["binance", "coinbase", "kraken"]
    
    # Rate limiting config (milliseconds between requests)
    DEFAULT_REQUEST_DELAY_MS = 50
    
    def __init__(self):
        """Initialize exchange connections from configuration."""
        self.exchanges: Dict[str, ccxt.Exchange] = {}
        self.request_delays: Dict[str, float] = {}
        self.last_request_time: Dict[str, float] = {}
        
        self._initialize_exchanges()
    
    def _initialize_exchanges(self) -> None:
        """Initialize connections to all configured exchanges."""
        
        # Binance
        try:
            binance_config = {
                'enableRateLimit': True,
                'rateLimit': ExchangeConfig.REQUEST_DELAY_MS,
            }
            
            if ExchangeConfig.BINANCE_API_KEY and ExchangeConfig.BINANCE_SECRET:
                binance_config['apiKey'] = ExchangeConfig.BINANCE_API_KEY
                binance_config['secret'] = ExchangeConfig.BINANCE_SECRET
                logger.info("Initializing Binance with API credentials")
            else:
                logger.info("Initializing Binance in public API mode")
            
            self.exchanges['binance'] = ccxt.binance(binance_config)
            self.request_delays['binance'] = ExchangeConfig.REQUEST_DELAY_MS / 1000.0
            self.last_request_time['binance'] = 0
            logger.debug("✓ Binance exchange initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Binance: {e}")
        
        # Coinbase
        try:
            coinbase_config = {
                'enableRateLimit': True,
                'rateLimit': ExchangeConfig.REQUEST_DELAY_MS,
            }
            
            if ExchangeConfig.COINBASE_API_KEY and ExchangeConfig.COINBASE_SECRET:
                coinbase_config['apiKey'] = ExchangeConfig.COINBASE_API_KEY
                coinbase_config['secret'] = ExchangeConfig.COINBASE_SECRET
                logger.info("Initializing Coinbase with API credentials")
            else:
                logger.info("Initializing Coinbase in public API mode")
            
            self.exchanges['coinbase'] = ccxt.coinbase(coinbase_config)
            self.request_delays['coinbase'] = ExchangeConfig.REQUEST_DELAY_MS / 1000.0
            self.last_request_time['coinbase'] = 0
            logger.debug("✓ Coinbase exchange initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Coinbase: {e}")
        
        # Kraken
        try:
            kraken_config = {
                'enableRateLimit': True,
                'rateLimit': ExchangeConfig.REQUEST_DELAY_MS,
            }
            
            if ExchangeConfig.KRAKEN_API_KEY and ExchangeConfig.KRAKEN_SECRET:
                kraken_config['apiKey'] = ExchangeConfig.KRAKEN_API_KEY
                kraken_config['secret'] = ExchangeConfig.KRAKEN_SECRET
                logger.info("Initializing Kraken with API credentials")
            else:
                logger.info("Initializing Kraken in public API mode")
            
            self.exchanges['kraken'] = ccxt.kraken(kraken_config)
            self.request_delays['kraken'] = ExchangeConfig.REQUEST_DELAY_MS / 1000.0
            self.last_request_time['kraken'] = 0
            logger.debug("✓ Kraken exchange initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Kraken: {e}")
        
        logger.info(f"Exchange manager initialized with {len(self.exchanges)} exchange(s)")
    
    def get_exchanges(self) -> Dict[str, ccxt.Exchange]:
        """
        Get dictionary of initialized exchange objects.
        
        Returns:
            Dict mapping exchange names to ccxt.Exchange instances
        """
        return self.exchanges.copy()
    
    def _apply_rate_limit(self, exchange_name: str) -> None:
        """
        Apply rate limiting between requests.
        
        Args:
            exchange_name: Name of the exchange
        """
        if exchange_name not in self.last_request_time:
            return
        
        elapsed = asyncio.get_event_loop().time() - self.last_request_time[exchange_name]
        delay = self.request_delays.get(exchange_name, self.DEFAULT_REQUEST_DELAY_MS / 1000.0)
        
        if elapsed < delay:
            sleep_time = delay - elapsed
            logger.debug(f"Rate limiting {exchange_name}: sleeping {sleep_time:.3f}s")
            sleep(sleep_time)
        
        self.last_request_time[exchange_name] = asyncio.get_event_loop().time()
    
    def _retry_with_backoff(
        self,
        func,
        *args,
        max_retries: int = None,
        **kwargs
    ):
        """
        Retry a function with exponential backoff.
        
        Args:
            func: Function to retry
            *args: Positional arguments for func
            max_retries: Maximum number of retries (default from config)
            **kwargs: Keyword arguments for func
        
        Returns:
            Result of function call
        
        Raises:
            Exception: If all retries fail
        """
        max_retries = max_retries or ExchangeConfig.MAX_RETRIES
        
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except (ccxt.NetworkError, ccxt.ExchangeNotAvailable) as e:
                if attempt == max_retries - 1:
                    raise
                wait_time = ExchangeConfig.RETRY_DELAY_SECONDS * (2 ** attempt)
                logger.warning(
                    f"Exchange API error (attempt {attempt + 1}/{max_retries}): {e}. "
                    f"Retrying in {wait_time}s..."
                )
                sleep(wait_time)
            except ccxt.InvalidNonce:
                raise
            except ccxt.AuthenticationError as e:
                logger.error(f"Authentication error: {e}")
                raise
    
    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = 100,
        exchange: str = "binance"
    ) -> Optional[List[List]]:
        """
        Fetch OHLCV (candlestick) data for a trading pair.
        
        Args:
            symbol: Base symbol (e.g., 'BTC')
            timeframe: Candlestick timeframe (e.g., '1m', '5m', '1h', '1d')
            limit: Number of candles to fetch (default 100)
            exchange: Exchange name (default 'binance')
        
        Returns:
            List of [timestamp, open, high, low, close, volume] or None on failure
        """
        exchange_lower = exchange.lower()
        
        if exchange_lower not in self.exchanges:
            logger.error(f"Exchange '{exchange}' not initialized")
            return None
        
        # Get exchange-specific symbol
        exchange_symbol = get_exchange_symbol(symbol, exchange_lower)
        if not exchange_symbol:
            logger.warning(f"Symbol '{symbol}' not found for exchange '{exchange}'")
            return None
        
        try:
            exc = self.exchanges[exchange_lower]
            self._apply_rate_limit(exchange_lower)
            
            logger.debug(f"Fetching OHLCV {exchange_symbol} {timeframe} from {exchange}")
            ohlcv = self._retry_with_backoff(
                exc.fetch_ohlcv,
                exchange_symbol,
                timeframe,
                limit=limit
            )
            
            logger.debug(f"✓ Fetched {len(ohlcv)} candles for {symbol} on {exchange}")
            return ohlcv
            
        except ccxt.BadSymbol:
            logger.error(f"Invalid symbol '{exchange_symbol}' on {exchange}")
            return None
        except Exception as e:
            logger.error(f"Failed to fetch OHLCV for {symbol} on {exchange}: {e}")
            return None
    
    def fetch_ticker(
        self,
        symbol: str,
        exchange: str = "binance"
    ) -> Optional[Dict]:
        """
        Get current ticker information for a trading pair.
        
        Args:
            symbol: Base symbol (e.g., 'BTC')
            exchange: Exchange name (default 'binance')
        
        Returns:
            Ticker dict with 'bid', 'ask', 'last', 'volume', etc. or None on failure
        """
        exchange_lower = exchange.lower()
        
        if exchange_lower not in self.exchanges:
            logger.error(f"Exchange '{exchange}' not initialized")
            return None
        
        # Get exchange-specific symbol
        exchange_symbol = get_exchange_symbol(symbol, exchange_lower)
        if not exchange_symbol:
            logger.warning(f"Symbol '{symbol}' not found for exchange '{exchange}'")
            return None
        
        try:
            exc = self.exchanges[exchange_lower]
            self._apply_rate_limit(exchange_lower)
            
            logger.debug(f"Fetching ticker {exchange_symbol} from {exchange}")
            ticker = self._retry_with_backoff(
                exc.fetch_ticker,
                exchange_symbol
            )
            
            logger.debug(f"✓ Fetched ticker for {symbol} on {exchange}")
            return ticker
            
        except ccxt.BadSymbol:
            logger.error(f"Invalid symbol '{exchange_symbol}' on {exchange}")
            return None
        except Exception as e:
            logger.error(f"Failed to fetch ticker for {symbol} on {exchange}: {e}")
            return None
    
    def fetch_all_tickers(
        self,
        exchange: str = "binance"
    ) -> Optional[Dict[str, Dict]]:
        """
        Fetch tickers for all tracked cryptocurrencies on an exchange.
        
        Args:
            exchange: Exchange name (default 'binance')
        
        Returns:
            Dict of symbol -> ticker data or None on failure
        """
        exchange_lower = exchange.lower()
        
        if exchange_lower not in self.exchanges:
            logger.error(f"Exchange '{exchange}' not initialized")
            return None
        
        try:
            exc = self.exchanges[exchange_lower]
            self._apply_rate_limit(exchange_lower)
            
            logger.debug(f"Fetching all tickers from {exchange}")
            all_tickers = self._retry_with_backoff(
                exc.fetch_tickers
            )
            
            logger.debug(f"✓ Fetched {len(all_tickers)} tickers from {exchange}")
            return all_tickers
            
        except Exception as e:
            logger.error(f"Failed to fetch all tickers from {exchange}: {e}")
            return None
    
    def get_best_price(
        self,
        symbol: str,
        price_type: str = "last"
    ) -> Optional[Tuple[str, float]]:
        """
        Compare prices across all exchanges and return the best price.
        
        Args:
            symbol: Base symbol (e.g., 'BTC')
            price_type: Type of price to compare ('bid', 'ask', 'last') default 'last'
        
        Returns:
            Tuple of (exchange_name, best_price) or None if not found on any exchange
        """
        best_price = None
        best_exchange = None
        
        for exchange_name in self.SUPPORTED_EXCHANGES:
            if exchange_name not in self.exchanges:
                continue
            
            ticker = self.fetch_ticker(symbol, exchange_name)
            if not ticker or price_type not in ticker:
                logger.debug(f"No {price_type} price found for {symbol} on {exchange_name}")
                continue
            
            price = ticker.get(price_type)
            if price is None:
                continue
            
            # For "last" price, we want the highest ask/bid prices
            # For "bid", we want the highest bid
            # For "ask", we want the lowest ask
            if best_price is None:
                best_price = price
                best_exchange = exchange_name
            else:
                if price_type == "ask":
                    # Lower ask is better
                    if price < best_price:
                        best_price = price
                        best_exchange = exchange_name
                else:
                    # Higher bid/last is better
                    if price > best_price:
                        best_price = price
                        best_exchange = exchange_name
            
            logger.debug(f"{symbol} {price_type} on {exchange_name}: {price}")
        
        if best_exchange:
            logger.info(f"Best {price_type} for {symbol}: {best_price} on {best_exchange}")
            return (best_exchange, best_price)
        
        logger.warning(f"No prices found for {symbol} on any exchange")
        return None


# Global instance for convenience
_exchange_manager: Optional[ExchangeManager] = None


def get_exchange_manager() -> ExchangeManager:
    """
    Get or create the global exchange manager instance.
    
    Returns:
        ExchangeManager instance
    """
    global _exchange_manager
    if _exchange_manager is None:
        _exchange_manager = ExchangeManager()
    return _exchange_manager


def get_exchanges() -> Dict[str, ccxt.Exchange]:
    """
    Get dictionary of initialized exchange objects.
    
    Returns:
        Dict mapping exchange names to ccxt.Exchange instances
    """
    return get_exchange_manager().get_exchanges()


def fetch_ohlcv(
    symbol: str,
    timeframe: str = "1h",
    limit: int = 100,
    exchange: str = "binance"
) -> Optional[List[List]]:
    """
    Fetch OHLCV (candlestick) data for a trading pair.
    
    Args:
        symbol: Base symbol (e.g., 'BTC')
        timeframe: Candlestick timeframe (e.g., '1m', '5m', '1h', '1d')
        limit: Number of candles to fetch (default 100)
        exchange: Exchange name (default 'binance')
    
    Returns:
        List of [timestamp, open, high, low, close, volume] or None on failure
    """
    return get_exchange_manager().fetch_ohlcv(symbol, timeframe, limit, exchange)


def fetch_ticker(
    symbol: str,
    exchange: str = "binance"
) -> Optional[Dict]:
    """
    Get current ticker information for a trading pair.
    
    Args:
        symbol: Base symbol (e.g., 'BTC')
        exchange: Exchange name (default 'binance')
    
    Returns:
        Ticker dict with 'bid', 'ask', 'last', 'volume', etc. or None on failure
    """
    return get_exchange_manager().fetch_ticker(symbol, exchange)


def fetch_all_tickers(
    exchange: str = "binance"
) -> Optional[Dict[str, Dict]]:
    """
    Fetch tickers for all tracked cryptocurrencies on an exchange.
    
    Args:
        exchange: Exchange name (default 'binance')
    
    Returns:
        Dict of symbol -> ticker data or None on failure
    """
    return get_exchange_manager().fetch_all_tickers(exchange)


def get_best_price(
    symbol: str,
    price_type: str = "last"
) -> Optional[Tuple[str, float]]:
    """
    Compare prices across all exchanges and return the best price.
    
    Args:
        symbol: Base symbol (e.g., 'BTC')
        price_type: Type of price to compare ('bid', 'ask', 'last')
    
    Returns:
        Tuple of (exchange_name, best_price) or None if not found on any exchange
    """
    return get_exchange_manager().get_best_price(symbol, price_type)
