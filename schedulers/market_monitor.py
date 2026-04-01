"""
Market Monitor Job for Crypto Trading Bot.
Monitors live market data, tracks statistics, and updates the database with latest market information.
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from collections import defaultdict

from data.candle_fetcher import get_candle_fetcher
from data.market_data import ExchangeManager
from data.database import Database
from config import BotConfig, get_non_stablecoin_symbols

logger = logging.getLogger(__name__)


class MarketMonitor:
    """
    Monitors live market data and tracks market statistics.
    Fetches latest candles, maintains database, and calculates aggregate market metrics.
    """
    
    # Default exchange for market monitoring
    DEFAULT_EXCHANGE = "binance"
    
    # Number of recent candles to fetch per symbol/timeframe
    LIVE_DATA_LIMIT = 10
    
    # Number of candles to use for calculating statistics
    STATS_CANDLE_LIMIT = 100
    
    def __init__(self):
        """Initialize the MarketMonitor."""
        self.candle_fetcher = get_candle_fetcher()
        self.exchange_manager = ExchangeManager()
        self.database = Database()
        self.last_market_snapshot: Optional[Dict[str, Any]] = None
        self.last_stats_update: Optional[datetime] = None
        logger.info("MarketMonitor initialized")
    
    def update_market_data(self, exchange: str = DEFAULT_EXCHANGE) -> Dict[str, int]:
        """
        Fetch and store latest candles for all tracked symbols across all timeframes.
        
        Args:
            exchange: Exchange name (default 'binance')
        
        Returns:
            Dictionary mapping symbol -> total candles inserted
        """
        logger.info(f"Starting market data update on {exchange}...")
        
        try:
            # Fetch live data for all symbols and timeframes
            results = self.candle_fetcher.update_live_data(
                exchange=exchange,
                limit=self.LIVE_DATA_LIMIT
            )
            
            # Aggregate results by symbol
            symbol_totals = {}
            for symbol, timeframe_results in results.items():
                total = sum(count for count in timeframe_results.values() if count >= 0)
                symbol_totals[symbol] = total
            
            total_candles = sum(symbol_totals.values())
            logger.info(
                f"Market data update complete. Inserted {total_candles} candles across "
                f"{len(symbol_totals)} symbols"
            )
            return symbol_totals
            
        except Exception as e:
            logger.error(f"Failed to update market data: {e}")
            return {}
    
    def get_market_snapshot(self, exchange: str = DEFAULT_EXCHANGE) -> Dict[str, Any]:
        """
        Get current market snapshot with prices, volumes, and changes.
        Uses latest candles from the database.
        
        Args:
            exchange: Exchange name (default 'binance')
        
        Returns:
            Dictionary containing:
            {
                'timestamp': datetime,
                'symbols': {
                    'BTC': {'price': 45000, 'volume': 1000000, 'change_24h': 2.5, ...},
                    'ETH': {...},
                    ...
                },
                'total_symbols': int,
                'exchange': str
            }
        """
        logger.debug(f"Generating market snapshot from {exchange}...")
        
        try:
            symbols = get_non_stablecoin_symbols()
            symbol_data = {}
            
            for symbol in symbols:
                try:
                    # Get latest 1h candle for current price
                    candles_1h = self.database.get_candles(
                        symbol=symbol,
                        timeframe="1h",
                        limit=2,
                        exchange=exchange
                    )
                    
                    if not candles_1h:
                        continue
                    
                    latest = candles_1h[0]
                    previous = candles_1h[1] if len(candles_1h) > 1 else latest
                    
                    # Calculate change
                    price_change = latest['close'] - previous['close']
                    price_change_pct = (price_change / previous['close'] * 100) if previous['close'] > 0 else 0
                    
                    symbol_data[symbol] = {
                        'price': latest['close'],
                        'open': latest['open'],
                        'high': latest['high'],
                        'low': latest['low'],
                        'volume': latest['volume'],
                        'change': price_change,
                        'change_pct': price_change_pct,
                        'timestamp': latest['timestamp']
                    }
                    
                except Exception as e:
                    logger.warning(f"Failed to get snapshot for {symbol}: {e}")
                    continue
            
            snapshot = {
                'timestamp': datetime.utcnow().isoformat(),
                'symbols': symbol_data,
                'total_symbols': len(symbol_data),
                'exchange': exchange
            }
            
            self.last_market_snapshot = snapshot
            logger.debug(f"Generated market snapshot for {len(symbol_data)} symbols")
            return snapshot
            
        except Exception as e:
            logger.error(f"Failed to generate market snapshot: {e}")
            return {
                'timestamp': datetime.utcnow().isoformat(),
                'symbols': {},
                'total_symbols': 0,
                'exchange': exchange,
                'error': str(e)
            }
    
    def calculate_market_stats(self, exchange: str = DEFAULT_EXCHANGE) -> Dict[str, Any]:
        """
        Calculate aggregated market statistics based on latest candles.
        
        Args:
            exchange: Exchange name (default 'binance')
        
        Returns:
            Dictionary containing:
            {
                'total_market_cap_change': float,
                'gainers': int,
                'losers': int,
                'unchanged': int,
                'avg_volume_change': float,
                'volatility_index': float,
                'strongest_symbol': {'symbol': 'BTC', 'change_pct': 5.2},
                'weakest_symbol': {'symbol': 'ETH', 'change_pct': -2.1},
                'timestamp': str
            }
        """
        logger.debug("Calculating market statistics...")
        
        try:
            snapshot = self.get_market_snapshot(exchange)
            symbols_data = snapshot.get('symbols', {})
            
            if not symbols_data:
                logger.warning("No symbol data available for market statistics")
                return {
                    'total_market_cap_change': 0.0,
                    'gainers': 0,
                    'losers': 0,
                    'unchanged': 0,
                    'avg_volume_change': 0.0,
                    'volatility_index': 0.0,
                    'timestamp': datetime.utcnow().isoformat(),
                    'error': 'No symbol data available'
                }
            
            # Calculate gainers/losers
            gainers = 0
            losers = 0
            unchanged = 0
            changes = []
            volumes = []
            
            for symbol, data in symbols_data.items():
                change_pct = data.get('change_pct', 0)
                
                if change_pct > 0.01:  # Small threshold to avoid floating point issues
                    gainers += 1
                elif change_pct < -0.01:
                    losers += 1
                else:
                    unchanged += 1
                
                changes.append(change_pct)
                volumes.append(data.get('volume', 0))
            
            # Calculate aggregate metrics
            total_market_cap_change = sum(changes)
            avg_volume_change = sum(volumes) / len(volumes) if volumes else 0
            
            # Simple volatility index: standard deviation of price changes
            volatility_index = self._calculate_volatility(changes)
            
            # Find strongest and weakest
            sorted_by_change = sorted(
                symbols_data.items(),
                key=lambda x: x[1].get('change_pct', 0),
                reverse=True
            )
            
            strongest = None
            weakest = None
            
            if sorted_by_change:
                strongest = {
                    'symbol': sorted_by_change[0][0],
                    'change_pct': sorted_by_change[0][1].get('change_pct', 0)
                }
                weakest = {
                    'symbol': sorted_by_change[-1][0],
                    'change_pct': sorted_by_change[-1][1].get('change_pct', 0)
                }
            
            stats = {
                'total_market_cap_change': round(total_market_cap_change, 2),
                'gainers': gainers,
                'losers': losers,
                'unchanged': unchanged,
                'avg_volume_change': round(avg_volume_change, 2),
                'volatility_index': round(volatility_index, 4),
                'strongest_symbol': strongest,
                'weakest_symbol': weakest,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            self.last_stats_update = datetime.utcnow()
            logger.info(
                f"Market stats: {gainers} gainers, {losers} losers, "
                f"volatility index: {volatility_index:.4f}"
            )
            return stats
            
        except Exception as e:
            logger.error(f"Failed to calculate market statistics: {e}")
            return {
                'total_market_cap_change': 0.0,
                'gainers': 0,
                'losers': 0,
                'unchanged': 0,
                'avg_volume_change': 0.0,
                'volatility_index': 0.0,
                'timestamp': datetime.utcnow().isoformat(),
                'error': str(e)
            }
    
    def run_monitor_cycle(
        self,
        exchange: str = DEFAULT_EXCHANGE,
        update_data: bool = True,
        calculate_stats: bool = True
    ) -> Dict[str, Any]:
        """
        Execute a complete monitoring cycle.
        
        Args:
            exchange: Exchange name (default 'binance')
            update_data: Whether to fetch and update market data
            calculate_stats: Whether to calculate market statistics
        
        Returns:
            Dictionary with results from the monitoring cycle
        """
        logger.info("Starting market monitor cycle...")
        
        cycle_result = {
            'timestamp': datetime.utcnow().isoformat(),
            'exchange': exchange,
            'success': True,
            'errors': []
        }
        
        try:
            # Update market data
            if update_data:
                try:
                    data_update = self.update_market_data(exchange=exchange)
                    cycle_result['market_data_update'] = {
                        'symbols_updated': len(data_update),
                        'total_candles': sum(data_update.values())
                    }
                except Exception as e:
                    error_msg = f"Market data update failed: {e}"
                    logger.error(error_msg)
                    cycle_result['errors'].append(error_msg)
            
            # Get market snapshot
            try:
                snapshot = self.get_market_snapshot(exchange=exchange)
                cycle_result['snapshot'] = {
                    'symbols_tracked': snapshot.get('total_symbols', 0),
                    'has_error': 'error' in snapshot
                }
            except Exception as e:
                error_msg = f"Market snapshot failed: {e}"
                logger.error(error_msg)
                cycle_result['errors'].append(error_msg)
            
            # Calculate statistics
            if calculate_stats:
                try:
                    stats = self.calculate_market_stats(exchange=exchange)
                    cycle_result['statistics'] = {
                        'gainers': stats.get('gainers', 0),
                        'losers': stats.get('losers', 0),
                        'volatility_index': stats.get('volatility_index', 0.0),
                        'strongest_symbol': stats.get('strongest_symbol'),
                        'weakest_symbol': stats.get('weakest_symbol')
                    }
                except Exception as e:
                    error_msg = f"Market statistics calculation failed: {e}"
                    logger.error(error_msg)
                    cycle_result['errors'].append(error_msg)
            
            cycle_result['success'] = len(cycle_result['errors']) == 0
            
            if cycle_result['success']:
                logger.info("Market monitor cycle completed successfully")
            else:
                logger.warning(f"Market monitor cycle completed with {len(cycle_result['errors'])} errors")
            
            return cycle_result
            
        except Exception as e:
            logger.error(f"Market monitor cycle failed: {e}")
            cycle_result['success'] = False
            cycle_result['errors'].append(f"Cycle execution failed: {e}")
            return cycle_result
    
    @staticmethod
    def _calculate_volatility(changes: List[float]) -> float:
        """
        Calculate simple volatility index as standard deviation of price changes.
        
        Args:
            changes: List of price change percentages
        
        Returns:
            Standard deviation of changes
        """
        if not changes or len(changes) < 2:
            return 0.0
        
        mean = sum(changes) / len(changes)
        variance = sum((x - mean) ** 2 for x in changes) / len(changes)
        std_dev = variance ** 0.5
        
        return std_dev
