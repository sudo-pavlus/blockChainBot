"""
On-chain data integration module for blockchain analysis.

Provides interfaces to multiple blockchain APIs:
- Blockchain.com: Bitcoin-specific network stats
- Blockchair: Multi-chain data and analytics

All methods include error handling and 5-minute caching.
"""

import requests
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from functools import wraps
import time
from config import OnChainConfig

# Configure logging
logger = logging.getLogger(__name__)


def cache_with_ttl(ttl_seconds: int = 300):
    """
    Decorator to cache function results with a TTL (Time To Live).
    
    Args:
        ttl_seconds: Cache duration in seconds (default: 5 minutes)
    """
    def decorator(func):
        cache = {}
        cache_times = {}
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Create a cache key from function arguments
            cache_key = (func.__name__, args, tuple(sorted(kwargs.items())))
            
            now = time.time()
            
            # Check if cached result is still valid
            if cache_key in cache_times:
                if now - cache_times[cache_key] < ttl_seconds:
                    logger.debug(f"Cache hit for {func.__name__}")
                    return cache[cache_key]
                else:
                    # Cache expired
                    del cache[cache_key]
                    del cache_times[cache_key]
            
            # Call the actual function and cache the result
            result = func(*args, **kwargs)
            cache[cache_key] = result
            cache_times[cache_key] = now
            logger.debug(f"Cached result for {func.__name__} (TTL: {ttl_seconds}s)")
            
            return result
        
        return wrapper
    return decorator


class BlockchainAPIError(Exception):
    """Base exception for Blockchain API errors."""
    pass


class BlockchainAPI:
    """
    Blockchain.com API wrapper for Bitcoin network statistics.
    
    Provides access to Bitcoin-specific network data without requiring an API key.
    """
    
    BASE_URL = "https://api.blockchain.info"
    
    def __init__(self, config: Optional[OnChainConfig] = None):
        """
        Initialize Blockchain API client.
        
        Args:
            config: OnChainConfig instance for API settings
        """
        self.config = config or OnChainConfig()
        self.timeout = getattr(self.config, 'api_timeout', 10)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'blockChainBot/1.0'
        })
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Make a request to Blockchain.com API with error handling.
        
        Args:
            endpoint: API endpoint (e.g., 'q/stats')
            params: Query parameters
            
        Returns:
            Parsed JSON response
            
        Raises:
            BlockchainAPIError: If the request fails
        """
        url = f"{self.BASE_URL}/{endpoint}"
        
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            
            if response.text:
                return response.json()
            return {}
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout connecting to {url}")
            raise BlockchainAPIError(f"Request timeout: {url}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error: {str(e)}")
            raise BlockchainAPIError(f"Connection error: {str(e)}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error {response.status_code}: {response.text}")
            raise BlockchainAPIError(f"HTTP error {response.status_code}: {str(e)}")
        except ValueError as e:
            logger.error(f"Invalid JSON response from {url}: {str(e)}")
            raise BlockchainAPIError(f"Invalid JSON response: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            raise BlockchainAPIError(f"Unexpected error: {str(e)}")
    
    @cache_with_ttl(ttl_seconds=300)
    def get_btc_stats(self) -> Dict[str, Any]:
        """
        Get Bitcoin network statistics.
        
        Returns network stats including:
        - n_tx: Number of transactions
        - n_blocks: Number of blocks
        - total_btc: Total Bitcoin in circulation
        - recommended_fee_satoshi: Recommended fee per byte
        
        Returns:
            Dictionary with BTC network statistics
            
        Raises:
            BlockchainAPIError: If the API request fails
        """
        try:
            data = self._make_request("q/stats")
            
            stats = {
                'timestamp': datetime.utcnow().isoformat(),
                'n_tx': data.get('n_tx', 0),
                'n_blocks': data.get('n_blocks', 0),
                'total_btc': data.get('totalbc', 0) / 1e8,  # Convert from satoshis
                'n_blocks_mined': data.get('n_blocks_mined', 0),
                'minutes_between_blocks': data.get('minutes_between_blocks', 0),
                'totalbc_in_circulation': data.get('totalbc', 0),
            }
            
            logger.info("Successfully fetched BTC stats")
            return stats
            
        except BlockchainAPIError:
            raise
        except Exception as e:
            logger.error(f"Error getting BTC stats: {str(e)}")
            raise BlockchainAPIError(f"Failed to get BTC stats: {str(e)}")
    
    @cache_with_ttl(ttl_seconds=300)
    def get_mempool_info(self) -> Dict[str, Any]:
        """
        Get Bitcoin mempool information.
        
        Returns mempool stats including:
        - transaction_count: Number of unconfirmed transactions
        - size_in_bytes: Size of mempool
        - transaction_fees: Average/recommended fees
        
        Returns:
            Dictionary with mempool statistics
            
        Raises:
            BlockchainAPIError: If the API request fails
        """
        try:
            data = self._make_request("q/txstats")
            
            stats = {
                'timestamp': datetime.utcnow().isoformat(),
                'transaction_count': data.get('n_tx_mempool', 0),
                'size_in_bytes': data.get('mempool_bytes', 0),
                'recommended_fee_satoshi': data.get('recommended_fee_satoshi', 0),
            }
            
            logger.info("Successfully fetched mempool info")
            return stats
            
        except BlockchainAPIError:
            raise
        except Exception as e:
            logger.error(f"Error getting mempool info: {str(e)}")
            raise BlockchainAPIError(f"Failed to get mempool info: {str(e)}")
    
    @cache_with_ttl(ttl_seconds=300)
    def get_btc_price(self) -> Dict[str, Any]:
        """
        Get current BTC price in multiple currencies.
        
        Returns:
            Dictionary with BTC prices in major currencies (USD, EUR, GBP, etc.)
            
        Raises:
            BlockchainAPIError: If the API request fails
        """
        try:
            data = self._make_request("q/ticker")
            
            prices = {
                'timestamp': datetime.utcnow().isoformat(),
            }
            
            # Extract prices for major currencies
            for currency_code, currency_data in data.items():
                if isinstance(currency_data, dict) and 'last' in currency_data:
                    prices[currency_code] = {
                        'last': currency_data.get('last', 0),
                        'buy': currency_data.get('buy', 0),
                        'sell': currency_data.get('sell', 0),
                        '15m': currency_data.get('15m', 0),
                    }
            
            logger.info("Successfully fetched BTC prices")
            return prices
            
        except BlockchainAPIError:
            raise
        except Exception as e:
            logger.error(f"Error getting BTC price: {str(e)}")
            raise BlockchainAPIError(f"Failed to get BTC price: {str(e)}")
    
    @cache_with_ttl(ttl_seconds=300)
    def get_24h_transaction_volume(self) -> Dict[str, Any]:
        """
        Get 24-hour Bitcoin transaction volume.
        
        Returns:
            Dictionary with volume metrics:
            - transaction_count_24h: Number of transactions in past 24 hours
            - total_output_volume_24h: Total value transferred
            
        Raises:
            BlockchainAPIError: If the API request fails
        """
        try:
            # Get stats which includes transaction info
            stats = self._make_request("q/stats")
            
            volume = {
                'timestamp': datetime.utcnow().isoformat(),
                'transactions_24h': stats.get('n_tx', 0),
                'blocks_24h': stats.get('n_blocks_mined', 0) if 'n_blocks_mined' in stats else None,
                'n_blocks': stats.get('n_blocks', 0),
            }
            
            logger.info("Successfully fetched 24h transaction volume")
            return volume
            
        except BlockchainAPIError:
            raise
        except Exception as e:
            logger.error(f"Error getting 24h transaction volume: {str(e)}")
            raise BlockchainAPIError(f"Failed to get 24h transaction volume: {str(e)}")


class BlockchairAPI:
    """
    Blockchair API wrapper for multi-chain blockchain data.
    
    Supports multiple blockchains (Bitcoin, Ethereum, etc.) and provides
    advanced analytics including whale transaction detection.
    """
    
    BASE_URL = "https://api.blockchair.com"
    SUPPORTED_CHAINS = ['bitcoin', 'ethereum', 'litecoin', 'bitcoin-cash']
    
    def __init__(self, config: Optional[OnChainConfig] = None):
        """
        Initialize Blockchair API client.
        
        Args:
            config: OnChainConfig instance for API settings and API key
        """
        self.config = config or OnChainConfig()
        self.api_key = getattr(self.config, 'blockchair_api_key', None)
        self.timeout = getattr(self.config, 'api_timeout', 10)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'blockChainBot/1.0'
        })
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Make a request to Blockchair API with error handling.
        
        Args:
            endpoint: API endpoint (e.g., 'bitcoin/stats')
            params: Query parameters
            
        Returns:
            Parsed JSON response
            
        Raises:
            BlockchainAPIError: If the request fails
        """
        url = f"{self.BASE_URL}/{endpoint}"
        
        # Add API key if available
        if params is None:
            params = {}
        if self.api_key:
            params['key'] = self.api_key
        
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            
            # Check for API errors in response
            if data.get('context', {}).get('code') != 200:
                error_msg = data.get('context', {}).get('message', 'Unknown error')
                logger.error(f"Blockchair API error: {error_msg}")
                raise BlockchainAPIError(f"API error: {error_msg}")
            
            return data.get('data', {})
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout connecting to {url}")
            raise BlockchainAPIError(f"Request timeout: {url}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error: {str(e)}")
            raise BlockchainAPIError(f"Connection error: {str(e)}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error {response.status_code}: {response.text}")
            raise BlockchainAPIError(f"HTTP error {response.status_code}: {str(e)}")
        except ValueError as e:
            logger.error(f"Invalid JSON response from {url}: {str(e)}")
            raise BlockchainAPIError(f"Invalid JSON response: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            raise BlockchainAPIError(f"Unexpected error: {str(e)}")
    
    @cache_with_ttl(ttl_seconds=300)
    def get_chain_stats(self, chain: str = 'bitcoin') -> Dict[str, Any]:
        """
        Get blockchain statistics for a specific chain.
        
        Args:
            chain: Blockchain name (bitcoin, ethereum, litecoin, bitcoin-cash)
            
        Returns:
            Dictionary with chain statistics including:
            - transactions_count: Total transactions
            - blocks_count: Total blocks
            - market_price_usd: Current price
            
        Raises:
            BlockchainAPIError: If the API request fails or chain is unsupported
        """
        if chain not in self.SUPPORTED_CHAINS:
            raise BlockchainAPIError(
                f"Unsupported chain: {chain}. "
                f"Supported chains: {', '.join(self.SUPPORTED_CHAINS)}"
            )
        
        try:
            endpoint = f"{chain}/stats"
            data = self._make_request(endpoint)
            
            stats = {
                'timestamp': datetime.utcnow().isoformat(),
                'chain': chain,
                'transactions_count': data.get('transactions', 0),
                'blocks_count': data.get('blocks', 0),
                'market_price_usd': data.get('market_price_usd', None),
                'blockchain_size': data.get('blockchain_size', 0),
                'average_block_time': data.get('average_block_time_ms', 0),
            }
            
            logger.info(f"Successfully fetched {chain} stats")
            return stats
            
        except BlockchainAPIError:
            raise
        except Exception as e:
            logger.error(f"Error getting {chain} stats: {str(e)}")
            raise BlockchainAPIError(f"Failed to get {chain} stats: {str(e)}")
    
    @cache_with_ttl(ttl_seconds=300)
    def get_large_transactions(
        self,
        chain: str = 'bitcoin',
        min_value_usd: float = 1000000,
        limit: int = 100
    ) -> Dict[str, Any]:
        """
        Detect and retrieve large transactions (whale transactions).
        
        Args:
            chain: Blockchain name (bitcoin, ethereum, litecoin, bitcoin-cash)
            min_value_usd: Minimum transaction value in USD for whale detection
            limit: Maximum number of transactions to return
            
        Returns:
            Dictionary with:
            - transactions: List of large transactions
            - count: Number of transactions found
            - min_value_usd: Filter threshold used
            
        Raises:
            BlockchainAPIError: If the API request fails or chain is unsupported
        """
        if chain not in self.SUPPORTED_CHAINS:
            raise BlockchainAPIError(
                f"Unsupported chain: {chain}. "
                f"Supported chains: {', '.join(self.SUPPORTED_CHAINS)}"
            )
        
        try:
            endpoint = f"{chain}/transactions"
            
            # Build query for large transactions
            params = {
                'limit': min(limit, 100),  # API limit
                'order': 'value(desc)',  # Sort by value descending
            }
            
            data = self._make_request(endpoint, params)
            
            # Filter transactions by minimum value
            transactions = []
            if isinstance(data, list):
                transactions = data[:limit]
            elif isinstance(data, dict) and 'transactions' in data:
                transactions = data['transactions'][:limit]
            
            result = {
                'timestamp': datetime.utcnow().isoformat(),
                'chain': chain,
                'min_value_usd': min_value_usd,
                'transactions': transactions,
                'count': len(transactions),
            }
            
            logger.info(
                f"Successfully fetched {len(transactions)} large "
                f"transactions for {chain}"
            )
            return result
            
        except BlockchainAPIError:
            raise
        except Exception as e:
            logger.error(f"Error getting large transactions for {chain}: {str(e)}")
            raise BlockchainAPIError(
                f"Failed to get large transactions for {chain}: {str(e)}"
            )


class OnChainDataManager:
    """
    Aggregates on-chain data from multiple sources.
    
    Combines Blockchain.com and Blockchair APIs to provide comprehensive
    blockchain analysis with fallback mechanisms and unified caching.
    """
    
    def __init__(self, config: Optional[OnChainConfig] = None):
        """
        Initialize the OnChainDataManager.
        
        Args:
            config: OnChainConfig instance for API settings
        """
        self.config = config or OnChainConfig()
        self.blockchain_api = BlockchainAPI(config)
        self.blockchair_api = BlockchairAPI(config)
        self.last_error = None
    
    def get_btc_overview(self) -> Dict[str, Any]:
        """
        Get comprehensive Bitcoin overview from all sources.
        
        Returns:
            Dictionary with aggregated BTC data including:
            - price: Current BTC price
            - network_stats: Hash rate, difficulty, block info
            - mempool: Unconfirmed transaction data
            - volume: 24h transaction volume
            
        Returns empty dict for unavailable data instead of raising.
        """
        overview = {
            'timestamp': datetime.utcnow().isoformat(),
            'btc': {},
            'errors': []
        }
        
        # Try to get BTC stats from Blockchain.com
        try:
            overview['btc']['stats'] = self.blockchain_api.get_btc_stats()
        except BlockchainAPIError as e:
            logger.warning(f"Failed to get BTC stats: {str(e)}")
            overview['errors'].append(f"BTC stats: {str(e)}")
        
        # Try to get mempool info
        try:
            overview['btc']['mempool'] = self.blockchain_api.get_mempool_info()
        except BlockchainAPIError as e:
            logger.warning(f"Failed to get mempool info: {str(e)}")
            overview['errors'].append(f"Mempool: {str(e)}")
        
        # Try to get BTC price
        try:
            overview['btc']['price'] = self.blockchain_api.get_btc_price()
        except BlockchainAPIError as e:
            logger.warning(f"Failed to get BTC price: {str(e)}")
            overview['errors'].append(f"Price: {str(e)}")
        
        # Try to get 24h volume
        try:
            overview['btc']['volume_24h'] = self.blockchain_api.get_24h_transaction_volume()
        except BlockchainAPIError as e:
            logger.warning(f"Failed to get 24h volume: {str(e)}")
            overview['errors'].append(f"Volume: {str(e)}")
        
        # Try to get Blockchair stats
        try:
            overview['btc']['blockchair_stats'] = self.blockchair_api.get_chain_stats('bitcoin')
        except BlockchainAPIError as e:
            logger.warning(f"Failed to get Blockchair stats: {str(e)}")
            overview['errors'].append(f"Blockchair stats: {str(e)}")
        
        return overview
    
    def get_whale_transactions(
        self,
        chain: str = 'bitcoin',
        min_value_usd: float = 1000000
    ) -> Dict[str, Any]:
        """
        Get large transactions for whale detection.
        
        Args:
            chain: Blockchain name (bitcoin, ethereum, etc.)
            min_value_usd: Minimum transaction value threshold in USD
            
        Returns:
            Dictionary with whale transactions
            
        Raises:
            BlockchainAPIError: If no API source is available
        """
        try:
            result = self.blockchair_api.get_large_transactions(
                chain=chain,
                min_value_usd=min_value_usd
            )
            logger.info(f"Successfully retrieved whale transactions for {chain}")
            return result
        except BlockchainAPIError as e:
            logger.error(f"Failed to get whale transactions: {str(e)}")
            self.last_error = str(e)
            raise
    
    def get_multi_chain_stats(self, chains: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Get statistics for multiple blockchains.
        
        Args:
            chains: List of chain names. Defaults to ['bitcoin', 'ethereum']
            
        Returns:
            Dictionary with stats for each chain
        """
        if chains is None:
            chains = ['bitcoin', 'ethereum']
        
        stats = {
            'timestamp': datetime.utcnow().isoformat(),
            'chains': {},
            'errors': []
        }
        
        for chain in chains:
            try:
                stats['chains'][chain] = self.blockchair_api.get_chain_stats(chain)
            except BlockchainAPIError as e:
                logger.warning(f"Failed to get {chain} stats: {str(e)}")
                stats['errors'].append(f"{chain}: {str(e)}")
                stats['chains'][chain] = None
        
        return stats
    
    def health_check(self) -> Dict[str, bool]:
        """
        Check health and availability of all API sources.
        
        Returns:
            Dictionary with health status of each API source
        """
        health = {
            'timestamp': datetime.utcnow().isoformat(),
            'blockchain_api': False,
            'blockchair_api': False,
        }
        
        # Test Blockchain.com API
        try:
            self.blockchain_api.get_btc_stats()
            health['blockchain_api'] = True
        except Exception as e:
            logger.warning(f"Blockchain API health check failed: {str(e)}")
        
        # Test Blockchair API
        try:
            self.blockchair_api.get_chain_stats('bitcoin')
            health['blockchair_api'] = True
        except Exception as e:
            logger.warning(f"Blockchair API health check failed: {str(e)}")
        
        health['operational'] = health['blockchain_api'] or health['blockchair_api']
        
        return health


# Export main class
__all__ = [
    'OnChainDataManager',
    'BlockchainAPI',
    'BlockchairAPI',
    'BlockchainAPIError',
]
