"""
Trading System Package (Phase 2)

This package contains the core trading infrastructure including:
- Strategy interface and implementations
- Order management
- Position tracking
- Risk management
- Paper trading and backtesting

Modules:
    strategies: Strategy interface and implementations
    risk_manager: Position sizing and risk validation
    executor: Order execution
    paper_trading: Simulated portfolio trading
    backtester: Historical strategy testing
"""

from .strategies import Strategy, SignalData
from .risk_manager import RiskManager
from .executor import OrderExecutor
from .paper_trading import PaperTradingEngine
from .backtester import Backtester

__all__ = [
    'Strategy',
    'SignalData',
    'RiskManager',
    'OrderExecutor',
    'PaperTradingEngine',
    'Backtester',
]
