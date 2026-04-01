"""
Technical Indicator Module for Crypto Trading Bot.

Implements core technical indicators using NumPy (no TA-Lib dependency):
- RSI (Relative Strength Index)
- MACD (Moving Average Convergence Divergence)
- Bollinger Bands
- EMA and SMA (moving averages)

All functions return aligned arrays with NaN values for initial periods where
calculation is not possible.
"""

import numpy as np
from typing import Tuple, Dict
from config.settings import IndicatorConfig


def calculate_ema(prices: np.ndarray, period: int) -> np.ndarray:
    """
    Calculate Exponential Moving Average (EMA).
    
    Args:
        prices: Array of prices
        period: EMA period
        
    Returns:
        EMA array with NaN values for initial period
    """
    if len(prices) < period:
        return np.full_like(prices, np.nan, dtype=float)
    
    prices = np.asarray(prices, dtype=float)
    ema = np.full_like(prices, np.nan, dtype=float)
    
    # Smoothing factor
    multiplier = 2 / (period + 1)
    
    # Find first valid price (accounting for NaN)
    valid_idx = np.where(~np.isnan(prices))[0]
    if len(valid_idx) < period:
        return ema
    
    # Start from first position where we have 'period' valid values
    start_idx = valid_idx[period - 1]
    
    # First EMA is the simple average of first 'period' valid values
    ema[start_idx] = np.mean(prices[valid_idx[:period]])
    
    # Calculate EMA for remaining values
    for i in range(start_idx + 1, len(prices)):
        if np.isnan(prices[i]):
            continue
        ema[i] = prices[i] * multiplier + ema[i - 1] * (1 - multiplier)
    
    return ema


def calculate_sma(prices: np.ndarray, period: int) -> np.ndarray:
    """
    Calculate Simple Moving Average (SMA).
    
    Args:
        prices: Array of prices
        period: SMA period
        
    Returns:
        SMA array with NaN values for initial period
    """
    if len(prices) < period:
        return np.full_like(prices, np.nan, dtype=float)
    
    prices = np.asarray(prices, dtype=float)
    sma = np.full_like(prices, np.nan, dtype=float)
    
    # Use convolution for efficient calculation
    cumsum = np.cumsum(np.insert(prices, 0, 0))
    sma[period - 1:] = (cumsum[period:] - cumsum[:-period]) / period
    
    return sma


def calculate_rsi(prices: np.ndarray, period: int = 14) -> np.ndarray:
    """
    Calculate Relative Strength Index (RSI) using Wilder's smoothing method.
    
    Formula:
        RSI = 100 - (100 / (1 + RS))
        RS = Average Gain / Average Loss
    
    Args:
        prices: Array of closing prices
        period: RSI period (default: 14)
        
    Returns:
        RSI array (0-100) with NaN values for initial period
    """
    if len(prices) < period + 1:
        return np.full_like(prices, np.nan, dtype=float)
    
    prices = np.asarray(prices, dtype=float)
    rsi = np.full_like(prices, np.nan, dtype=float)
    
    # Calculate price changes
    deltas = np.diff(prices)
    
    # Separate gains and losses
    gains = np.where(deltas > 0, deltas, 0)
    losses = np.where(deltas < 0, -deltas, 0)
    
    # Initial average gain and loss (simple average for first period)
    avg_gain = np.mean(gains[:period])
    avg_loss = np.mean(losses[:period])
    
    # Calculate RSI for each point starting from period
    for i in range(period, len(prices)):
        # Wilder's smoothing
        if i == period:
            # First calculation uses the initial averages
            pass
        else:
            # Subsequent calculations use Wilder's smoothing
            idx = i - 1
            avg_gain = (avg_gain * (period - 1) + gains[idx]) / period
            avg_loss = (avg_loss * (period - 1) + losses[idx]) / period
        
        # Calculate RS and RSI
        rs = avg_gain / avg_loss if avg_loss != 0 else 0
        rsi[i] = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_macd(
    prices: np.ndarray,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Calculate MACD (Moving Average Convergence Divergence).
    
    Components:
        MACD Line: EMA(12) - EMA(26)
        Signal Line: EMA(9) of MACD Line
        Histogram: MACD Line - Signal Line
    
    Args:
        prices: Array of closing prices
        fast: Fast EMA period (default: 12)
        slow: Slow EMA period (default: 26)
        signal: Signal EMA period (default: 9)
        
    Returns:
        Tuple of (macd_line, signal_line, histogram) arrays
    """
    if len(prices) < slow + signal:
        return (
            np.full_like(prices, np.nan, dtype=float),
            np.full_like(prices, np.nan, dtype=float),
            np.full_like(prices, np.nan, dtype=float)
        )
    
    prices = np.asarray(prices, dtype=float)
    
    # Calculate EMAs
    ema_fast = calculate_ema(prices, fast)
    ema_slow = calculate_ema(prices, slow)
    
    # Calculate MACD line (difference of EMAs)
    macd_line = ema_fast - ema_slow
    
    # Calculate Signal line (EMA of MACD)
    signal_line = calculate_ema(macd_line, signal)
    
    # Calculate Histogram (MACD - Signal)
    histogram = macd_line - signal_line
    
    return macd_line, signal_line, histogram


def calculate_bollinger_bands(
    prices: np.ndarray,
    period: int = 20,
    std_dev: float = 2.0
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Calculate Bollinger Bands.
    
    Components:
        Middle Band: SMA(period)
        Upper Band: Middle + (std_dev × Standard Deviation)
        Lower Band: Middle - (std_dev × Standard Deviation)
    
    Args:
        prices: Array of closing prices
        period: Period for SMA and standard deviation (default: 20)
        std_dev: Number of standard deviations (default: 2.0)
        
    Returns:
        Tuple of (upper_band, middle_band, lower_band) arrays
    """
    if len(prices) < period:
        return (
            np.full_like(prices, np.nan, dtype=float),
            np.full_like(prices, np.nan, dtype=float),
            np.full_like(prices, np.nan, dtype=float)
        )
    
    prices = np.asarray(prices, dtype=float)
    
    # Calculate middle band (SMA)
    middle_band = calculate_sma(prices, period)
    
    # Calculate standard deviation
    std_bands = np.full_like(prices, np.nan, dtype=float)
    
    for i in range(period - 1, len(prices)):
        std_bands[i] = np.std(prices[i - period + 1:i + 1])
    
    # Calculate upper and lower bands
    upper_band = middle_band + (std_dev * std_bands)
    lower_band = middle_band - (std_dev * std_bands)
    
    return upper_band, middle_band, lower_band


def calculate_atr(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    period: int = 14
) -> np.ndarray:
    """
    Calculate Average True Range (ATR).
    
    True Range = max(
        high - low,
        |high - previous_close|,
        |low - previous_close|
    )
    
    Args:
        high: Array of high prices
        low: Array of low prices
        close: Array of closing prices
        period: ATR period (default: 14)
        
    Returns:
        ATR array with NaN values for initial period
    """
    if len(high) < period + 1:
        return np.full_like(close, np.nan, dtype=float)
    
    high = np.asarray(high, dtype=float)
    low = np.asarray(low, dtype=float)
    close = np.asarray(close, dtype=float)
    
    # Calculate True Range
    tr1 = high - low
    tr2 = np.abs(high - np.roll(close, 1))
    tr3 = np.abs(low - np.roll(close, 1))
    
    # True Range is the max of the three
    tr = np.maximum(tr1, np.maximum(tr2, tr3))
    tr[0] = np.nan  # First value has no previous close
    
    # Calculate ATR using EMA
    atr = np.full_like(close, np.nan, dtype=float)
    
    # Initial ATR is simple average of first 'period' TR values
    atr[period - 1] = np.nanmean(tr[1:period])
    
    # Wilder's smoothing
    multiplier = 1 / period
    for i in range(period, len(close)):
        atr[i] = atr[i - 1] * (1 - multiplier) + tr[i] * multiplier
    
    return atr


def calculate_obv(close: np.ndarray, volume: np.ndarray) -> np.ndarray:
    """
    Calculate On-Balance Volume (OBV).
    
    OBV = previous_OBV + volume (if close > previous_close)
    OBV = previous_OBV (if close == previous_close)
    OBV = previous_OBV - volume (if close < previous_close)
    
    Args:
        close: Array of closing prices
        volume: Array of volumes
        
    Returns:
        OBV array
    """
    close = np.asarray(close, dtype=float)
    volume = np.asarray(volume, dtype=float)
    
    obv = np.zeros(len(close))
    
    for i in range(1, len(close)):
        if close[i] > close[i - 1]:
            obv[i] = obv[i - 1] + volume[i]
        elif close[i] < close[i - 1]:
            obv[i] = obv[i - 1] - volume[i]
        else:
            obv[i] = obv[i - 1]
    
    return obv


def calculate_stochastic_rsi(
    prices: np.ndarray,
    rsi_period: int = 14,
    stoch_period: int = 14,
    smooth_k: int = 3,
    smooth_d: int = 3
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Calculate Stochastic RSI.
    
    Combines RSI with Stochastic oscillator principles.
    
    Args:
        prices: Array of closing prices
        rsi_period: RSI period (default: 14)
        stoch_period: Stochastic period (default: 14)
        smooth_k: K smoothing period (default: 3)
        smooth_d: D smoothing period (default: 3)
        
    Returns:
        Tuple of (stoch_k, stoch_d) arrays (both 0-100)
    """
    if len(prices) < rsi_period + stoch_period + smooth_d:
        return (
            np.full_like(prices, np.nan, dtype=float),
            np.full_like(prices, np.nan, dtype=float)
        )
    
    # First calculate RSI
    rsi = calculate_rsi(prices, rsi_period)
    
    # Calculate Stochastic RSI: ((RSI - min RSI) / (max RSI - min RSI)) * 100
    stoch_rsi_raw = np.full_like(prices, np.nan, dtype=float)
    
    for i in range(rsi_period + stoch_period - 1, len(rsi)):
        window = rsi[i - stoch_period + 1:i + 1]
        min_rsi = np.nanmin(window)
        max_rsi = np.nanmax(window)
        
        if max_rsi - min_rsi != 0:
            stoch_rsi_raw[i] = ((rsi[i] - min_rsi) / (max_rsi - min_rsi)) * 100
        else:
            stoch_rsi_raw[i] = 50
    
    # Smooth K and D lines
    stoch_k = calculate_sma(stoch_rsi_raw, smooth_k)
    stoch_d = calculate_sma(stoch_k, smooth_d)
    
    return stoch_k, stoch_d


def detect_ema_crossover(
    prices: np.ndarray,
    fast_period: int = 9,
    slow_period: int = 21
) -> np.ndarray:
    """
    Detect EMA crossovers (fast crossing slow).
    
    Returns crossover signals:
    - 1 = bullish cross (fast EMA crosses above slow EMA)
    - -1 = bearish cross (fast EMA crosses below slow EMA)
    - 0 = no cross
    
    Args:
        prices: Array of prices
        fast_period: Fast EMA period (default: 9)
        slow_period: Slow EMA period (default: 21)
        
    Returns:
        Crossover signal array (-1, 0, or 1)
    """
    if len(prices) < slow_period + 1:
        return np.zeros(len(prices), dtype=int)
    
    prices = np.asarray(prices, dtype=float)
    
    # Calculate EMAs
    ema_fast = calculate_ema(prices, fast_period)
    ema_slow = calculate_ema(prices, slow_period)
    
    # Initialize signal array
    signals = np.zeros(len(prices), dtype=int)
    
    # Detect crossovers
    for i in range(1, len(prices)):
        # Skip if either EMA is NaN
        if np.isnan(ema_fast[i]) or np.isnan(ema_slow[i]):
            continue
        if np.isnan(ema_fast[i - 1]) or np.isnan(ema_slow[i - 1]):
            continue
        
        # Bullish crossover: fast goes from below to above slow
        if ema_fast[i - 1] <= ema_slow[i - 1] and ema_fast[i] > ema_slow[i]:
            signals[i] = 1
        # Bearish crossover: fast goes from above to below slow
        elif ema_fast[i - 1] >= ema_slow[i - 1] and ema_fast[i] < ema_slow[i]:
            signals[i] = -1
    
    return signals


def detect_sma_crossover(
    prices: np.ndarray,
    fast_period: int = 20,
    slow_period: int = 50
) -> np.ndarray:
    """
    Detect SMA crossovers (fast crossing slow).
    
    Returns crossover signals:
    - 1 = bullish cross (fast SMA crosses above slow SMA)
    - -1 = bearish cross (fast SMA crosses below slow SMA)
    - 0 = no cross
    
    Args:
        prices: Array of prices
        fast_period: Fast SMA period (default: 20)
        slow_period: Slow SMA period (default: 50)
        
    Returns:
        Crossover signal array (-1, 0, or 1)
    """
    if len(prices) < slow_period + 1:
        return np.zeros(len(prices), dtype=int)
    
    prices = np.asarray(prices, dtype=float)
    
    # Calculate SMAs
    sma_fast = calculate_sma(prices, fast_period)
    sma_slow = calculate_sma(prices, slow_period)
    
    # Initialize signal array
    signals = np.zeros(len(prices), dtype=int)
    
    # Detect crossovers
    for i in range(1, len(prices)):
        # Skip if either SMA is NaN
        if np.isnan(sma_fast[i]) or np.isnan(sma_slow[i]):
            continue
        if np.isnan(sma_fast[i - 1]) or np.isnan(sma_slow[i - 1]):
            continue
        
        # Bullish crossover: fast goes from below to above slow
        if sma_fast[i - 1] <= sma_slow[i - 1] and sma_fast[i] > sma_slow[i]:
            signals[i] = 1
        # Bearish crossover: fast goes from above to below slow
        elif sma_fast[i - 1] >= sma_slow[i - 1] and sma_fast[i] < sma_slow[i]:
            signals[i] = -1
    
    return signals


def calculate_all_emas(prices: np.ndarray, config: IndicatorConfig = None) -> dict:
    """
    Calculate all EMA periods from IndicatorConfig.
    
    Args:
        prices: Array of prices
        config: IndicatorConfig instance (uses defaults if None)
        
    Returns:
        Dictionary with EMA values for each period (key: f"ema_{period}")
    """
    config = config or IndicatorConfig()
    prices = np.asarray(prices, dtype=float)
    
    emas = {}
    for period in config.EMA_PERIODS:
        emas[f"ema_{period}"] = calculate_ema(prices, period)
    
    return emas


def calculate_all_smas(prices: np.ndarray, config: IndicatorConfig = None) -> dict:
    """
    Calculate all SMA periods from IndicatorConfig.
    
    Args:
        prices: Array of prices
        config: IndicatorConfig instance (uses defaults if None)
        
    Returns:
        Dictionary with SMA values for each period (key: f"sma_{period}")
    """
    config = config or IndicatorConfig()
    prices = np.asarray(prices, dtype=float)
    
    smas = {}
    for period in config.SMA_PERIODS:
        smas[f"sma_{period}"] = calculate_sma(prices, period)
    
    return smas


def find_swing_high_low(
    highs: np.ndarray,
    lows: np.ndarray,
    lookback: int = None
) -> Tuple[float, float]:
    """
    Find the highest high and lowest low in the lookback period.
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        lookback: Number of candles to look back (default: IndicatorConfig.FIBO_LOOKBACK)
        
    Returns:
        Tuple of (swing_high, swing_low)
    """
    if lookback is None:
        lookback = IndicatorConfig.FIBO_LOOKBACK
    
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    
    if len(highs) < lookback:
        # If we have fewer candles than lookback, use all available data
        swing_high = np.nanmax(highs)
        swing_low = np.nanmin(lows)
    else:
        # Use the most recent lookback period
        swing_high = np.nanmax(highs[-lookback:])
        swing_low = np.nanmin(lows[-lookback:])
    
    return swing_high, swing_low


def calculate_fibonacci_levels(
    swing_high: float,
    swing_low: float,
    direction: str = 'up'
) -> Dict[str, float]:
    """
    Calculate Fibonacci retracement levels.
    
    Standard Fibonacci retracement levels:
    - 0%: Entry point (high or low depending on direction)
    - 23.6%: First retracement
    - 38.2%: Second retracement
    - 50%: Midpoint
    - 61.8%: Golden ratio / Phi
    - 78.6%: Deep retracement
    - 100%: Full retracement to opposite point
    
    Args:
        swing_high: Highest high price in the period
        swing_low: Lowest low price in the period
        direction: 'up' for retracement from high, 'down' for retracement from low
                   (default: 'up')
        
    Returns:
        Dictionary with level names as keys and prices as values:
        {
            '0%': float,
            '23.6%': float,
            '38.2%': float,
            '50%': float,
            '61.8%': float,
            '78.6%': float,
            '100%': float
        }
    """
    price_range = swing_high - swing_low
    
    if direction.lower() == 'up':
        # Retracement from high down to low
        levels = {
            '0%': swing_high,
            '23.6%': swing_high - (price_range * 0.236),
            '38.2%': swing_high - (price_range * 0.382),
            '50%': swing_high - (price_range * 0.50),
            '61.8%': swing_high - (price_range * 0.618),
            '78.6%': swing_high - (price_range * 0.786),
            '100%': swing_low
        }
    else:  # direction == 'down'
        # Retracement from low up to high
        levels = {
            '0%': swing_low,
            '23.6%': swing_low + (price_range * 0.236),
            '38.2%': swing_low + (price_range * 0.382),
            '50%': swing_low + (price_range * 0.50),
            '61.8%': swing_low + (price_range * 0.618),
            '78.6%': swing_low + (price_range * 0.786),
            '100%': swing_high
        }
    
    return levels


def get_current_fib_zone(
    current_price: float,
    fib_levels: Dict[str, float]
) -> str:
    """
    Determine which Fibonacci zone the current price is in.
    
    Args:
        current_price: Current market price
        fib_levels: Dictionary of Fibonacci levels (from calculate_fibonacci_levels)
        
    Returns:
        String description of the zone, e.g., "Between 38.2% and 50%"
    """
    # Sort levels by price value
    sorted_levels = sorted(fib_levels.items(), key=lambda x: x[1])
    
    # Find which zone the current price is in
    for i in range(len(sorted_levels) - 1):
        level_name_1, price_1 = sorted_levels[i]
        level_name_2, price_2 = sorted_levels[i + 1]
        
        if price_1 <= current_price <= price_2:
            return f"Between {level_name_1} and {level_name_2}"
    
    # If price is outside the range, return the closest zone
    if current_price < sorted_levels[0][1]:
        return f"Below {sorted_levels[0][0]}"
    else:
        return f"Above {sorted_levels[-1][0]}"


class TechnicalIndicators:
    """
    Unified interface for technical indicator calculations.
    Uses IndicatorConfig for parameter management.
    """
    
    def __init__(self, config: IndicatorConfig = None):
        """
        Initialize technical indicators with configuration.
        
        Args:
            config: IndicatorConfig instance (uses defaults if None)
        """
        self.config = config or IndicatorConfig()
    
    def calculate_all(
        self,
        prices: np.ndarray,
        high: np.ndarray = None,
        low: np.ndarray = None,
        volume: np.ndarray = None
    ) -> dict:
        """
        Calculate all available indicators.
        
        Args:
            prices: Closing prices
            high: High prices (optional, for ATR)
            low: Low prices (optional, for ATR)
            volume: Trading volume (optional, for OBV)
            
        Returns:
            Dictionary with all calculated indicators
        """
        indicators = {}
        
        # RSI
        indicators['rsi'] = calculate_rsi(prices, self.config.RSI_PERIOD)
        
        # MACD
        macd, signal, hist = calculate_macd(
            prices,
            self.config.MACD_FAST,
            self.config.MACD_SLOW,
            self.config.MACD_SIGNAL
        )
        indicators['macd'] = macd
        indicators['macd_signal'] = signal
        indicators['macd_histogram'] = hist
        
        # Bollinger Bands
        upper, middle, lower = calculate_bollinger_bands(
            prices,
            self.config.BB_PERIOD,
            self.config.BB_STD_DEV
        )
        indicators['bb_upper'] = upper
        indicators['bb_middle'] = middle
        indicators['bb_lower'] = lower
        
        # EMAs
        for period in self.config.EMA_PERIODS:
            indicators[f'ema_{period}'] = calculate_ema(prices, period)
        
        # SMAs
        for period in self.config.SMA_PERIODS:
            indicators[f'sma_{period}'] = calculate_sma(prices, period)
        
        # ATR (if OHLC data provided)
        if high is not None and low is not None:
            indicators['atr'] = calculate_atr(high, low, prices, self.config.ATR_PERIOD)
        
        # OBV (if volume provided)
        if volume is not None:
            indicators['obv'] = calculate_obv(prices, volume)
        
        # Stochastic RSI
        stoch_k, stoch_d = calculate_stochastic_rsi(
            prices,
            self.config.RSI_PERIOD,
            self.config.STOCH_RSI_PERIOD,
            self.config.STOCH_RSI_SMOOTH_K,
            self.config.STOCH_RSI_SMOOTH_D
        )
        indicators['stoch_rsi_k'] = stoch_k
        indicators['stoch_rsi_d'] = stoch_d
        
        # EMA Crossovers (using standard periods from config)
        if len(self.config.EMA_PERIODS) >= 2:
            # Default to 9/21 if available
            ema_periods = sorted(self.config.EMA_PERIODS)
            if 9 in ema_periods and 21 in ema_periods:
                indicators['ema_9_21_cross'] = detect_ema_crossover(prices, 9, 21)
            elif len(ema_periods) >= 2:
                # Use first two periods if 9/21 not available
                indicators[f'ema_{ema_periods[0]}_{ema_periods[1]}_cross'] = detect_ema_crossover(
                    prices, ema_periods[0], ema_periods[1]
                )
        
        # SMA Crossovers (using standard periods from config)
        if len(self.config.SMA_PERIODS) >= 2:
            # Default to 20/50 if available
            sma_periods = sorted(self.config.SMA_PERIODS)
            if 20 in sma_periods and 50 in sma_periods:
                indicators['sma_20_50_cross'] = detect_sma_crossover(prices, 20, 50)
            elif len(sma_periods) >= 2:
                # Use first two periods if 20/50 not available
                indicators[f'sma_{sma_periods[0]}_{sma_periods[1]}_cross'] = detect_sma_crossover(
                    prices, sma_periods[0], sma_periods[1]
                )
        
        return indicators
    
    def detect_ema_crossover(
        self,
        prices: np.ndarray,
        fast_period: int = 9,
        slow_period: int = 21
    ) -> np.ndarray:
        """
        Detect EMA crossovers using instance configuration.
        
        Args:
            prices: Array of prices
            fast_period: Fast EMA period (default: 9)
            slow_period: Slow EMA period (default: 21)
            
        Returns:
            Crossover signal array (-1, 0, or 1)
        """
        return detect_ema_crossover(prices, fast_period, slow_period)
    
    def detect_sma_crossover(
        self,
        prices: np.ndarray,
        fast_period: int = 20,
        slow_period: int = 50
    ) -> np.ndarray:
        """
        Detect SMA crossovers using instance configuration.
        
        Args:
            prices: Array of prices
            fast_period: Fast SMA period (default: 20)
            slow_period: Slow SMA period (default: 50)
            
        Returns:
            Crossover signal array (-1, 0, or 1)
        """
        return detect_sma_crossover(prices, fast_period, slow_period)
    
    def calculate_all_emas(self, prices: np.ndarray) -> dict:
        """
        Calculate all EMA periods from configuration.
        
        Args:
            prices: Array of prices
            
        Returns:
            Dictionary with EMA values for each period
        """
        return calculate_all_emas(prices, self.config)
    
    def calculate_all_smas(self, prices: np.ndarray) -> dict:
        """
        Calculate all SMA periods from configuration.
        
        Args:
            prices: Array of prices
            
        Returns:
            Dictionary with SMA values for each period
        """
        return calculate_all_smas(prices, self.config)
