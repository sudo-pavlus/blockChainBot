"""
Trading Strategies Package

This package contains the strategy interface and all concrete strategy implementations
for the Phase 2 trading system.

Modules:
    base: Abstract Strategy base class defining the strategy interface
    
Example:
    >>> from trading.strategies import Strategy
    >>> 
    >>> class MyStrategy(Strategy):
    ...     name = "My Trading Strategy"
    ...     description = "A custom trading strategy"
    ...     timeframe = "1h"
    ...     
    ...     def analyze(self, market_data, indicators):
    ...         # Implementation
    ...         pass
    ...     
    ...     def get_strategy_name(self):
    ...         return self.name
    ...     
    ...     def get_parameters(self):
    ...         return {}
"""

from .base import Strategy, SignalData

__all__ = [
    'Strategy',
    'SignalData',
]
