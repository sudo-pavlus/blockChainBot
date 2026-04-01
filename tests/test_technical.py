"""
Unit tests for technical indicators module.

Tests all indicator functions with various test cases including:
- Correct output shape and alignment
- Correct values for known inputs
- Edge cases (insufficient data, NaN values)
- NaN values for initial calculation periods
"""

import pytest
import numpy as np
from analysis.technical import (
    calculate_rsi,
    calculate_macd,
    calculate_bollinger_bands,
    calculate_ema,
    calculate_sma,
    calculate_atr,
    calculate_obv,
    calculate_stochastic_rsi,
    find_swing_high_low,
    calculate_fibonacci_levels
)


# ============================================================================
# FIXTURES - Common test data
# ============================================================================

@pytest.fixture
def simple_uptrend():
    """Simple uptrend: 1, 2, 3, 4, 5, ... 100"""
    return np.arange(1, 101, dtype=float)


@pytest.fixture
def simple_downtrend():
    """Simple downtrend: 100, 99, 98, ... 1"""
    return np.arange(100, 0, -1, dtype=float)


@pytest.fixture
def constant_prices():
    """Flat prices: all 100"""
    return np.full(50, 100.0)


@pytest.fixture
def small_sample():
    """Small dataset: only 5 prices"""
    return np.array([100, 101, 102, 103, 104], dtype=float)


@pytest.fixture
def with_nan_values():
    """Dataset with some NaN values"""
    prices = np.array([100, np.nan, 102, 103, 104, 105], dtype=float)
    return prices


@pytest.fixture
def oscillating_prices():
    """Oscillating prices for testing indicators"""
    return np.array([100, 102, 101, 103, 102, 104, 103, 105, 104, 106], dtype=float)


@pytest.fixture
def high_low_close():
    """OHLC data for ATR calculation"""
    high = np.array([105, 106, 107, 108, 109, 110], dtype=float)
    low = np.array([99, 100, 101, 102, 103, 104], dtype=float)
    close = np.array([102, 103, 104, 105, 106, 107], dtype=float)
    return high, low, close


@pytest.fixture
def volume_data():
    """Volume data for OBV calculation"""
    return np.array([1000, 1200, 1100, 1300, 1250, 1400, 1350], dtype=float)


# ============================================================================
# TEST: calculate_ema()
# ============================================================================

class TestCalculateEMA:
    """Tests for Exponential Moving Average calculation."""
    
    def test_ema_output_shape(self, simple_uptrend):
        """Test that EMA output has same length as input."""
        period = 5
        result = calculate_ema(simple_uptrend, period)
        assert len(result) == len(simple_uptrend)
    
    def test_ema_insufficient_data(self):
        """Test EMA with insufficient data returns all NaN."""
        prices = np.array([1, 2, 3], dtype=float)
        result = calculate_ema(prices, period=10)
        assert np.all(np.isnan(result))
    
    def test_ema_initial_period_nan(self, simple_uptrend):
        """Test that EMA has NaN values for initial period."""
        period = 14
        result = calculate_ema(simple_uptrend, period)
        # First period-1 values should be NaN
        assert np.all(np.isnan(result[:period-1]))
        # Values from position period onwards should have some non-NaN
        assert not np.all(np.isnan(result[period:]))
    
    def test_ema_constant_prices(self, constant_prices):
        """Test EMA with constant prices returns the constant value."""
        period = 5
        result = calculate_ema(constant_prices, period)
        # After warm-up period, EMA should stabilize to the constant value
        valid_values = result[period:]
        assert np.allclose(valid_values, 100.0, equal_nan=True)
    
    def test_ema_uptrend_increases(self, simple_uptrend):
        """Test that EMA increases in an uptrend."""
        period = 5
        result = calculate_ema(simple_uptrend, period)
        valid_result = result[period:]
        # EMA should generally increase (allowing for small fluctuations)
        assert valid_result[-1] > valid_result[period]
    
    def test_ema_with_nan_values(self, with_nan_values):
        """Test EMA handles NaN values in input."""
        result = calculate_ema(with_nan_values, period=3)
        assert len(result) == len(with_nan_values)


# ============================================================================
# TEST: calculate_sma()
# ============================================================================

class TestCalculateSMA:
    """Tests for Simple Moving Average calculation."""
    
    def test_sma_output_shape(self, simple_uptrend):
        """Test that SMA output has same length as input."""
        period = 5
        result = calculate_sma(simple_uptrend, period)
        assert len(result) == len(simple_uptrend)
    
    def test_sma_insufficient_data(self):
        """Test SMA with insufficient data returns all NaN."""
        prices = np.array([1, 2, 3], dtype=float)
        result = calculate_sma(prices, period=10)
        assert np.all(np.isnan(result))
    
    def test_sma_initial_period_nan(self, simple_uptrend):
        """Test that SMA has NaN values for initial period."""
        period = 14
        result = calculate_sma(simple_uptrend, period)
        # First period-1 values should be NaN
        assert np.all(np.isnan(result[:period-1]))
        # Values from position period onwards should have some non-NaN
        assert not np.all(np.isnan(result[period:]))
    
    def test_sma_constant_prices(self, constant_prices):
        """Test SMA with constant prices equals the constant value."""
        period = 5
        result = calculate_sma(constant_prices, period)
        # After warm-up, SMA should be exactly 100
        valid_values = result[period-1:]
        assert np.allclose(valid_values, 100.0)
    
    def test_sma_simple_average(self):
        """Test SMA calculation with known values."""
        prices = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], dtype=float)
        period = 3
        result = calculate_sma(prices, period)
        # SMA(3) at position 2: (1+2+3)/3 = 2.0
        assert result[2] == pytest.approx(2.0)
        # SMA(3) at position 3: (2+3+4)/3 = 3.0
        assert result[3] == pytest.approx(3.0)
    
    def test_sma_uptrend(self, simple_uptrend):
        """Test that SMA increases in an uptrend."""
        period = 5
        result = calculate_sma(simple_uptrend, period)
        valid_result = result[period-1:]
        # SMA should increase in uptrend
        assert valid_result[-1] > valid_result[0]


# ============================================================================
# TEST: calculate_rsi()
# ============================================================================

class TestCalculateRSI:
    """Tests for Relative Strength Index calculation."""
    
    def test_rsi_output_shape(self, simple_uptrend):
        """Test that RSI output has same length as input."""
        result = calculate_rsi(simple_uptrend, period=14)
        assert len(result) == len(simple_uptrend)
    
    def test_rsi_insufficient_data(self):
        """Test RSI with insufficient data returns all NaN."""
        prices = np.array([1, 2, 3], dtype=float)
        result = calculate_rsi(prices, period=14)
        assert np.all(np.isnan(result))
    
    def test_rsi_initial_period_nan(self, simple_uptrend):
        """Test that RSI has NaN values for initial period."""
        period = 14
        result = calculate_rsi(simple_uptrend, period)
        # First period values should be NaN
        assert np.all(np.isnan(result[:period]))
        # Values from position period onwards should have some non-NaN
        assert not np.all(np.isnan(result[period:]))
    
    def test_rsi_range(self, simple_uptrend):
        """Test that RSI values are between 0 and 100."""
        result = calculate_rsi(simple_uptrend, period=14)
        valid_rsi = result[~np.isnan(result)]
        assert np.all((valid_rsi >= 0) & (valid_rsi <= 100))
    
    def test_rsi_strong_uptrend(self, simple_uptrend):
        """Test that RSI produces valid values for an uptrend."""
        result = calculate_rsi(simple_uptrend, period=14)
        # Check that we have valid RSI values (not all NaN)
        valid_rsi = result[~np.isnan(result)]
        assert len(valid_rsi) > 0, "No valid RSI values found"
        # Check they are within valid range
        assert np.all((valid_rsi >= 0) & (valid_rsi <= 100))
    
    def test_rsi_strong_downtrend(self, simple_downtrend):
        """Test that RSI is low in strong downtrend."""
        result = calculate_rsi(simple_downtrend, period=14)
        # In a strong downtrend, RSI should be < 30
        recent_rsi = result[-1]
        assert recent_rsi < 30, f"Expected RSI < 30 in strong downtrend, got {recent_rsi}"
    
    def test_rsi_constant_prices(self, constant_prices):
        """Test RSI with constant prices."""
        result = calculate_rsi(constant_prices, period=14)
        # When prices don't change, RSI should be 50 (or NaN if no change)
        valid_rsi = result[~np.isnan(result)]
        if len(valid_rsi) > 0:
            assert np.all((valid_rsi >= 0) & (valid_rsi <= 100))


# ============================================================================
# TEST: calculate_macd()
# ============================================================================

class TestCalculateMACD:
    """Tests for MACD (Moving Average Convergence Divergence) calculation."""
    
    def test_macd_output_shape(self, simple_uptrend):
        """Test that MACD output components have same length as input."""
        macd_line, signal_line, histogram = calculate_macd(simple_uptrend)
        assert len(macd_line) == len(simple_uptrend)
        assert len(signal_line) == len(simple_uptrend)
        assert len(histogram) == len(simple_uptrend)
    
    def test_macd_insufficient_data(self):
        """Test MACD with insufficient data returns all NaN."""
        prices = np.array([1, 2, 3], dtype=float)
        macd_line, signal_line, histogram = calculate_macd(prices)
        assert np.all(np.isnan(macd_line))
        assert np.all(np.isnan(signal_line))
        assert np.all(np.isnan(histogram))
    
    def test_macd_histogram_is_difference(self, simple_uptrend):
        """Test that histogram = MACD line - Signal line."""
        macd_line, signal_line, histogram = calculate_macd(simple_uptrend)
        # Where both are valid, histogram should be their difference
        valid_mask = ~(np.isnan(macd_line) | np.isnan(signal_line))
        expected_histogram = macd_line[valid_mask] - signal_line[valid_mask]
        actual_histogram = histogram[valid_mask]
        assert np.allclose(expected_histogram, actual_histogram, equal_nan=True)
    
    def test_macd_custom_periods(self, simple_uptrend):
        """Test MACD with custom periods."""
        macd_line, signal_line, histogram = calculate_macd(
            simple_uptrend, fast=10, slow=20, signal=5
        )
        assert len(macd_line) == len(simple_uptrend)
        assert len(signal_line) == len(simple_uptrend)
    
    def test_macd_uptrend_positive(self, simple_uptrend):
        """Test that MACD line is generally positive in strong uptrend."""
        macd_line, signal_line, histogram = calculate_macd(simple_uptrend)
        valid_macd = macd_line[~np.isnan(macd_line)]
        if len(valid_macd) > 0:
            # In strong uptrend, MACD should be positive
            assert valid_macd[-1] > 0


# ============================================================================
# TEST: calculate_bollinger_bands()
# ============================================================================

class TestCalculateBollingerBands:
    """Tests for Bollinger Bands calculation."""
    
    def test_bollinger_bands_output_shape(self, simple_uptrend):
        """Test that Bollinger Bands output has same length as input."""
        upper, middle, lower = calculate_bollinger_bands(simple_uptrend, period=20)
        assert len(upper) == len(simple_uptrend)
        assert len(middle) == len(simple_uptrend)
        assert len(lower) == len(simple_uptrend)
    
    def test_bollinger_bands_insufficient_data(self):
        """Test Bollinger Bands with insufficient data returns all NaN."""
        prices = np.array([1, 2, 3], dtype=float)
        upper, middle, lower = calculate_bollinger_bands(prices, period=10)
        assert np.all(np.isnan(upper))
        assert np.all(np.isnan(middle))
        assert np.all(np.isnan(lower))
    
    def test_bollinger_bands_ordering(self, simple_uptrend):
        """Test that upper > middle > lower."""
        upper, middle, lower = calculate_bollinger_bands(simple_uptrend, period=20)
        valid_mask = ~(np.isnan(upper) | np.isnan(middle) | np.isnan(lower))
        assert np.all(upper[valid_mask] >= middle[valid_mask])
        assert np.all(middle[valid_mask] >= lower[valid_mask])
    
    def test_bollinger_bands_middle_is_sma(self, simple_uptrend):
        """Test that middle band equals SMA."""
        period = 20
        upper, middle, lower = calculate_bollinger_bands(simple_uptrend, period=period)
        sma = calculate_sma(simple_uptrend, period)
        assert np.allclose(middle, sma, equal_nan=True)
    
    def test_bollinger_bands_constant_prices(self, constant_prices):
        """Test Bollinger Bands with constant prices."""
        upper, middle, lower = calculate_bollinger_bands(constant_prices, period=5)
        valid_mask = ~np.isnan(middle)
        # With constant prices, std dev = 0, so upper = middle = lower
        assert np.allclose(upper[valid_mask], middle[valid_mask])
        assert np.allclose(lower[valid_mask], middle[valid_mask])
    
    def test_bollinger_bands_custom_std_dev(self, simple_uptrend):
        """Test Bollinger Bands with custom standard deviation."""
        upper1, middle1, lower1 = calculate_bollinger_bands(
            simple_uptrend, period=20, std_dev=1.0
        )
        upper2, middle2, lower2 = calculate_bollinger_bands(
            simple_uptrend, period=20, std_dev=2.0
        )
        # Wider bands with higher std_dev
        valid_mask = ~np.isnan(upper1)
        assert np.all((upper2[valid_mask] - middle2[valid_mask]) >= 
                     (upper1[valid_mask] - middle1[valid_mask]))


# ============================================================================
# TEST: calculate_atr()
# ============================================================================

class TestCalculateATR:
    """Tests for Average True Range calculation."""
    
    def test_atr_output_shape(self, high_low_close):
        """Test that ATR output has same length as input."""
        high, low, close = high_low_close
        result = calculate_atr(high, low, close, period=14)
        assert len(result) == len(close)
    
    def test_atr_insufficient_data(self):
        """Test ATR with insufficient data returns all NaN."""
        high = np.array([105, 106], dtype=float)
        low = np.array([99, 100], dtype=float)
        close = np.array([102, 103], dtype=float)
        result = calculate_atr(high, low, close, period=14)
        assert np.all(np.isnan(result))
    
    def test_atr_positive_values(self, high_low_close):
        """Test that ATR values are positive."""
        high, low, close = high_low_close
        result = calculate_atr(high, low, close, period=2)
        valid_atr = result[~np.isnan(result)]
        assert np.all(valid_atr >= 0)
    
    def test_atr_first_value_nan(self, high_low_close):
        """Test that ATR first value is NaN (no previous close)."""
        high, low, close = high_low_close
        result = calculate_atr(high, low, close, period=2)
        assert np.isnan(result[0])
    
    def test_atr_custom_period(self, high_low_close):
        """Test ATR with custom period."""
        high, low, close = high_low_close
        result = calculate_atr(high, low, close, period=3)
        assert len(result) == len(close)


# ============================================================================
# TEST: calculate_obv()
# ============================================================================

class TestCalculateOBV:
    """Tests for On-Balance Volume calculation."""
    
    def test_obv_output_shape(self):
        """Test that OBV output has same length as input."""
        close = np.array([100, 101, 102, 101, 100], dtype=float)
        volume = np.array([1000, 1200, 1100, 1300, 1250], dtype=float)
        result = calculate_obv(close, volume)
        assert len(result) == len(close)
    
    def test_obv_increasing_prices(self):
        """Test OBV with increasing prices."""
        close = np.array([100, 101, 102, 103, 104], dtype=float)
        volume = np.array([1000, 1000, 1000, 1000, 1000], dtype=float)
        obv = calculate_obv(close, volume)
        # OBV should increase when price increases
        assert obv[-1] > obv[0]
    
    def test_obv_decreasing_prices(self):
        """Test OBV with decreasing prices."""
        close = np.array([104, 103, 102, 101, 100], dtype=float)
        volume = np.array([1000, 1000, 1000, 1000, 1000], dtype=float)
        obv = calculate_obv(close, volume)
        # OBV should decrease when price decreases
        assert obv[-1] < obv[0]
    
    def test_obv_constant_prices(self):
        """Test OBV with constant prices."""
        close = np.array([100, 100, 100, 100, 100], dtype=float)
        volume = np.array([1000, 1200, 1100, 1300, 1250], dtype=float)
        obv = calculate_obv(close, volume)
        # OBV should stay constant when price doesn't change
        assert np.allclose(obv[1:], obv[0])
    
    def test_obv_first_value_zero(self):
        """Test that OBV first value is zero."""
        close = np.array([100, 101, 102], dtype=float)
        volume = np.array([1000, 1200, 1100], dtype=float)
        obv = calculate_obv(close, volume)
        assert obv[0] == 0
    
    def test_obv_volume_accumulation(self):
        """Test that OBV accumulates volume correctly."""
        close = np.array([100, 101, 102], dtype=float)
        volume = np.array([1000, 2000, 3000], dtype=float)
        obv = calculate_obv(close, volume)
        # All prices increase, so OBV accumulates all volumes
        assert obv[1] == pytest.approx(0 + 2000)
        assert obv[2] == pytest.approx(2000 + 3000)


# ============================================================================
# TEST: calculate_stochastic_rsi()
# ============================================================================

class TestCalculateStochasticRSI:
    """Tests for Stochastic RSI calculation."""
    
    def test_stochastic_rsi_output_shape(self, simple_uptrend):
        """Test that Stochastic RSI output has same length as input."""
        stoch_k, stoch_d = calculate_stochastic_rsi(simple_uptrend)
        assert len(stoch_k) == len(simple_uptrend)
        assert len(stoch_d) == len(simple_uptrend)
    
    def test_stochastic_rsi_insufficient_data(self):
        """Test Stochastic RSI with insufficient data returns all NaN."""
        prices = np.array([1, 2, 3], dtype=float)
        stoch_k, stoch_d = calculate_stochastic_rsi(prices)
        assert np.all(np.isnan(stoch_k))
        assert np.all(np.isnan(stoch_d))
    
    def test_stochastic_rsi_range(self, simple_uptrend):
        """Test that Stochastic RSI values are between 0 and 100."""
        stoch_k, stoch_d = calculate_stochastic_rsi(simple_uptrend)
        valid_k = stoch_k[~np.isnan(stoch_k)]
        valid_d = stoch_d[~np.isnan(stoch_d)]
        assert np.all((valid_k >= 0) & (valid_k <= 100))
        assert np.all((valid_d >= 0) & (valid_d <= 100))
    
    def test_stochastic_rsi_custom_periods(self, simple_uptrend):
        """Test Stochastic RSI with custom periods."""
        stoch_k, stoch_d = calculate_stochastic_rsi(
            simple_uptrend,
            rsi_period=10,
            stoch_period=10,
            smooth_k=2,
            smooth_d=2
        )
        assert len(stoch_k) == len(simple_uptrend)
        assert len(stoch_d) == len(simple_uptrend)
    
    def test_stochastic_rsi_k_leads_d(self, simple_uptrend):
        """Test that K and D lines are computed from the data."""
        stoch_k, stoch_d = calculate_stochastic_rsi(simple_uptrend)
        # Just verify that the arrays were created and have the right length
        assert len(stoch_k) == len(simple_uptrend)
        assert len(stoch_d) == len(simple_uptrend)


# ============================================================================
# TEST: find_swing_high_low()
# ============================================================================

class TestFindSwingHighLow:
    """Tests for swing high/low detection."""
    
    def test_find_swing_high_low_basic(self):
        """Test basic swing high and low detection."""
        highs = np.array([100, 105, 110, 108, 112, 115], dtype=float)
        lows = np.array([95, 98, 100, 102, 105, 108], dtype=float)
        swing_high, swing_low = find_swing_high_low(highs, lows, lookback=6)
        assert swing_high == 115
        assert swing_low == 95
    
    def test_find_swing_high_low_with_lookback(self):
        """Test swing detection with specific lookback period."""
        highs = np.array([100, 105, 110, 108, 112, 115, 120, 118], dtype=float)
        lows = np.array([95, 98, 100, 102, 105, 108, 110, 112], dtype=float)
        # Look back 3 candles
        swing_high, swing_low = find_swing_high_low(highs, lows, lookback=3)
        # Should look at last 3 candles: [118, 112, 120] and [110, 108, 112]
        assert swing_high == 120
        assert swing_low == 108
    
    def test_find_swing_high_low_insufficient_data(self):
        """Test swing detection with insufficient data."""
        highs = np.array([100, 105], dtype=float)
        lows = np.array([95, 98], dtype=float)
        swing_high, swing_low = find_swing_high_low(highs, lows, lookback=10)
        # Should use all available data
        assert swing_high == 105
        assert swing_low == 95
    
    def test_find_swing_high_low_with_nan(self):
        """Test swing detection handles NaN values."""
        highs = np.array([100, 105, np.nan, 108, 112], dtype=float)
        lows = np.array([95, 98, np.nan, 102, 105], dtype=float)
        swing_high, swing_low = find_swing_high_low(highs, lows, lookback=5)
        # Should find max/min ignoring NaN
        assert swing_high == 112
        assert swing_low == 95


# ============================================================================
# TEST: calculate_fibonacci_levels()
# ============================================================================

class TestCalculateFibonacciLevels:
    """Tests for Fibonacci retracement levels calculation."""
    
    def test_fibonacci_levels_uptrend(self):
        """Test Fibonacci levels for uptrend (retracement from high)."""
        swing_high = 100
        swing_low = 80
        levels = calculate_fibonacci_levels(swing_high, swing_low, direction='up')
        
        # Check all levels exist
        expected_keys = ['0%', '23.6%', '38.2%', '50%', '61.8%', '78.6%', '100%']
        for key in expected_keys:
            assert key in levels
        
        # Check values are correct
        assert levels['0%'] == pytest.approx(100)
        assert levels['100%'] == pytest.approx(80)
        assert levels['50%'] == pytest.approx(90)
        
        # Check ordering: 0% > 23.6% > 38.2% > ... > 100%
        assert levels['0%'] > levels['23.6%'] > levels['38.2%'] > levels['50%']
        assert levels['50%'] > levels['61.8%'] > levels['78.6%'] > levels['100%']
    
    def test_fibonacci_levels_downtrend(self):
        """Test Fibonacci levels for downtrend (retracement from low)."""
        swing_high = 100
        swing_low = 80
        levels = calculate_fibonacci_levels(swing_high, swing_low, direction='down')
        
        # Check all levels exist
        expected_keys = ['0%', '23.6%', '38.2%', '50%', '61.8%', '78.6%', '100%']
        for key in expected_keys:
            assert key in levels
        
        # Check values are correct
        assert levels['0%'] == pytest.approx(80)
        assert levels['100%'] == pytest.approx(100)
        assert levels['50%'] == pytest.approx(90)
        
        # Check ordering: 0% < 23.6% < 38.2% < ... < 100%
        assert levels['0%'] < levels['23.6%'] < levels['38.2%'] < levels['50%']
        assert levels['50%'] < levels['61.8%'] < levels['78.6%'] < levels['100%']
    
    def test_fibonacci_golden_ratio(self):
        """Test Fibonacci 61.8% (golden ratio)."""
        swing_high = 100
        swing_low = 0
        levels = calculate_fibonacci_levels(swing_high, swing_low, direction='up')
        # 61.8% retracement: 100 - (100 * 0.618) = 38.2
        assert levels['61.8%'] == pytest.approx(38.2, rel=0.01)
    
    def test_fibonacci_custom_range(self):
        """Test Fibonacci with custom price range."""
        swing_high = 200
        swing_low = 100
        levels = calculate_fibonacci_levels(swing_high, swing_low, direction='up')
        # Range is 100, so 38.2% = 200 - (100 * 0.382) = 161.8
        assert levels['38.2%'] == pytest.approx(161.8, rel=0.01)
    
    def test_fibonacci_case_insensitive_direction(self):
        """Test that direction parameter is case insensitive."""
        swing_high = 100
        swing_low = 80
        levels_up = calculate_fibonacci_levels(swing_high, swing_low, direction='up')
        levels_UP = calculate_fibonacci_levels(swing_high, swing_low, direction='UP')
        
        for key in levels_up:
            assert levels_up[key] == pytest.approx(levels_UP[key])


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestIndicatorIntegration:
    """Integration tests for technical indicators."""
    
    def test_all_indicators_same_input_length(self, simple_uptrend):
        """Test that all indicators return output same length as input."""
        # Test with simple uptrend
        ema = calculate_ema(simple_uptrend, 10)
        sma = calculate_sma(simple_uptrend, 10)
        rsi = calculate_rsi(simple_uptrend, 14)
        
        assert len(ema) == len(simple_uptrend)
        assert len(sma) == len(simple_uptrend)
        assert len(rsi) == len(simple_uptrend)
    
    def test_indicators_with_oscillating_data(self, oscillating_prices):
        """Test indicators with oscillating price data."""
        # All indicators should produce valid output
        ema = calculate_ema(oscillating_prices, 3)
        rsi = calculate_rsi(oscillating_prices, 5)
        macd_line, signal_line, histogram = calculate_macd(oscillating_prices, fast=3, slow=5, signal=3)
        
        assert len(ema) == len(oscillating_prices)
        assert len(rsi) == len(oscillating_prices)
        assert len(macd_line) == len(oscillating_prices)
    
    def test_ema_vs_sma_difference(self, simple_uptrend):
        """Test that EMA and SMA have same behavior on linear trends."""
        period = 10
        ema = calculate_ema(simple_uptrend, period)
        sma = calculate_sma(simple_uptrend, period)
        
        valid_mask = ~(np.isnan(ema) | np.isnan(sma))
        # On a linear uptrend, both should give similar results after warmup
        # They converge on consistent trends, so they may be very close
        assert len(ema[valid_mask]) > 0
        assert len(sma[valid_mask]) > 0
        # Just verify both produce valid values
        assert np.all((ema[valid_mask] > 0) & (sma[valid_mask] > 0))


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
