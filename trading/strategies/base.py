"""
Abstract Strategy Base Class for Phase 2 Trading System

This module defines the Strategy interface that all concrete trading strategies
must implement. It enforces a consistent structure for strategy analysis,
signal generation, and risk management.

Example:
    Create a concrete strategy by inheriting from Strategy:
    
    class MomentumStrategy(Strategy):
        name = "Momentum Strategy"
        description = "Trades based on momentum indicators"
        timeframe = "1h"
        
        def analyze(self, market_data: dict, indicators: dict) -> dict:
            # Implementation specific to momentum strategy
            momentum = indicators.get('momentum', 0)
            if momentum > 0.7:
                return {
                    'signal': 'BUY',
                    'confidence': 0.85,
                    'entry_price': market_data['close'],
                    'stop_loss': market_data['close'] * 0.98,
                    'take_profit': market_data['close'] * 1.05
                }
            return {'signal': 'HOLD', 'confidence': 0.5}
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class SignalData:
    """Data structure for trading signals."""
    signal: str  # 'BUY', 'SELL', 'HOLD'
    confidence: float  # 0.0 to 1.0
    entry_price: float
    stop_loss: float
    take_profit: float
    reason: Optional[str] = None


class Strategy(ABC):
    """
    Abstract base class for all trading strategies.
    
    This class defines the interface that all trading strategies must implement
    to ensure consistency across the trading system. It provides both abstract
    methods that must be implemented and concrete helper methods for common
    trading operations.
    
    Attributes:
        name (str): Human-readable name of the strategy
        description (str): Detailed description of the strategy
        timeframe (str): Default timeframe for this strategy (e.g., '1h', '4h', '1d')
    """
    
    # Class attributes - must be overridden in subclasses
    name: str = "Base Strategy"
    description: str = "Base strategy interface"
    timeframe: str = "1h"
    
    def __init__(self):
        """Initialize the strategy with logging."""
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self.logger.info(f"Initialized strategy: {self.name}")
    
    @abstractmethod
    def analyze(self, market_data: Dict[str, Any], indicators: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze market data and indicators to generate a trading signal.
        
        This is the core method that must be implemented by all concrete strategies.
        It should analyze the provided market data and technical indicators to determine
        whether to buy, sell, or hold.
        
        Args:
            market_data (Dict[str, Any]): Current market data containing:
                - open (float): Opening price
                - high (float): Highest price in the period
                - low (float): Lowest price in the period
                - close (float): Closing price
                - volume (float): Trading volume
                - timestamp (int): Unix timestamp of the candle
                
            indicators (Dict[str, Any]): Pre-calculated technical indicators:
                - Examples: rsi, macd, bollinger_bands, sma, ema, etc.
                - Can be extended based on strategy requirements
        
        Returns:
            Dict[str, Any]: Signal data with keys:
                - signal (str): 'BUY', 'SELL', or 'HOLD'
                - confidence (float): 0.0 to 1.0, indicating signal strength
                - entry_price (float): Recommended entry price
                - stop_loss (float): Recommended stop loss price
                - take_profit (float): Recommended take profit price
                - reason (str, optional): Explanation of the signal
        
        Example:
            >>> signal = strategy.analyze(
            ...     {'open': 100, 'high': 105, 'low': 98, 'close': 102, 'volume': 1000},
            ...     {'rsi': 65, 'macd': 0.5}
            ... )
            >>> print(signal['signal'])  # 'BUY'
        """
        pass
    
    @abstractmethod
    def get_strategy_name(self) -> str:
        """
        Get the name of this strategy.
        
        Returns:
            str: Name of the strategy for logging and identification
        """
        pass
    
    @abstractmethod
    def get_parameters(self) -> Dict[str, Any]:
        """
        Get the current parameters of this strategy.
        
        Returns:
            Dict[str, Any]: Dictionary containing all configurable parameters
                and their current values. Examples:
                - {'rsi_oversold': 30, 'rsi_overbought': 70}
                - {'fast_ma': 12, 'slow_ma': 26}
        """
        pass
    
    # Concrete helper methods
    
    def validate_signal(self, signal_data: Dict[str, Any]) -> bool:
        """
        Validate that a signal has all required fields and valid values.
        
        This helper method ensures that signals generated by concrete strategies
        contain all necessary information and have valid values.
        
        Args:
            signal_data (Dict[str, Any]): Signal data to validate
        
        Returns:
            bool: True if signal is valid, False otherwise
        
        Raises:
            ValueError: If any required field is missing or invalid
        
        Example:
            >>> signal = {
            ...     'signal': 'BUY',
            ...     'confidence': 0.85,
            ...     'entry_price': 100.0,
            ...     'stop_loss': 98.0,
            ...     'take_profit': 105.0
            ... }
            >>> strategy.validate_signal(signal)
            True
        """
        required_fields = ['signal', 'confidence', 'entry_price', 'stop_loss', 'take_profit']
        
        # Check all required fields are present
        for field in required_fields:
            if field not in signal_data:
                self.logger.error(f"Missing required field: {field}")
                raise ValueError(f"Signal missing required field: {field}")
        
        # Validate signal type
        valid_signals = ['BUY', 'SELL', 'HOLD']
        if signal_data['signal'] not in valid_signals:
            self.logger.error(f"Invalid signal: {signal_data['signal']}")
            raise ValueError(f"Invalid signal. Must be one of {valid_signals}")
        
        # Validate confidence is between 0 and 1
        confidence = signal_data['confidence']
        if not isinstance(confidence, (int, float)) or confidence < 0.0 or confidence > 1.0:
            self.logger.error(f"Invalid confidence: {confidence}")
            raise ValueError(f"Confidence must be between 0.0 and 1.0, got {confidence}")
        
        # Validate prices are positive
        entry = signal_data['entry_price']
        stop_loss = signal_data['stop_loss']
        take_profit = signal_data['take_profit']
        
        if entry <= 0 or stop_loss <= 0 or take_profit <= 0:
            self.logger.error("Prices must be positive")
            raise ValueError("All prices must be positive values")
        
        # Validate logical price relationships
        if signal_data['signal'] == 'BUY':
            if stop_loss >= entry:
                self.logger.error(f"Invalid BUY signal: stop_loss ({stop_loss}) >= entry ({entry})")
                raise ValueError("For BUY signal: stop_loss must be less than entry_price")
            if take_profit <= entry:
                self.logger.error(f"Invalid BUY signal: take_profit ({take_profit}) <= entry ({entry})")
                raise ValueError("For BUY signal: take_profit must be greater than entry_price")
        
        elif signal_data['signal'] == 'SELL':
            if stop_loss <= entry:
                self.logger.error(f"Invalid SELL signal: stop_loss ({stop_loss}) <= entry ({entry})")
                raise ValueError("For SELL signal: stop_loss must be greater than entry_price")
            if take_profit >= entry:
                self.logger.error(f"Invalid SELL signal: take_profit ({take_profit}) >= entry ({entry})")
                raise ValueError("For SELL signal: take_profit must be less than entry_price")
        
        self.logger.debug(f"Signal validation passed: {signal_data['signal']}")
        return True
    
    def calculate_position_size(self, capital: float, risk_pct: float) -> float:
        """
        Calculate position size based on available capital and risk percentage.
        
        This helper method implements basic position sizing based on the
        percentage of capital the trader is willing to risk on a single trade.
        
        Formula: position_size = capital * (risk_pct / 100)
        
        Args:
            capital (float): Available trading capital in base currency
            risk_pct (float): Percentage of capital to risk per trade (0.1 to 5.0)
        
        Returns:
            float: Position size in base currency
        
        Raises:
            ValueError: If inputs are invalid
        
        Example:
            >>> capital = 10000  # $10,000 available
            >>> risk_pct = 2.0   # Risk 2% per trade
            >>> position_size = strategy.calculate_position_size(capital, risk_pct)
            >>> print(position_size)  # 200.0
        """
        if capital <= 0:
            self.logger.error(f"Capital must be positive, got {capital}")
            raise ValueError(f"Capital must be positive, got {capital}")
        
        if risk_pct <= 0 or risk_pct > 100:
            self.logger.error(f"Risk percentage must be between 0 and 100, got {risk_pct}")
            raise ValueError(f"Risk percentage must be between 0 and 100, got {risk_pct}")
        
        position_size = capital * (risk_pct / 100.0)
        
        self.logger.debug(f"Calculated position size: {position_size} from capital {capital} and risk {risk_pct}%")
        
        return position_size
    
    def __str__(self) -> str:
        """String representation of the strategy."""
        return f"{self.name} (Timeframe: {self.timeframe})"
    
    def __repr__(self) -> str:
        """Detailed representation of the strategy."""
        return f"<{self.__class__.__name__}: {self.name}>"
