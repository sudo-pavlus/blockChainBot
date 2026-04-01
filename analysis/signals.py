"""
Signal Scoring System for Crypto Trading Bot.

Provides SignalGenerator class that:
- Combines multiple technical indicators
- Generates composite BUY/SELL/HOLD signals
- Returns scores from -10 to +10 with confidence levels
- Provides reasoning for signal decisions
"""

from typing import Dict, List, Optional
import numpy as np
from config.settings import SignalConfig


class SignalGenerator:
    """
    Generates trading signals by combining technical indicators with weighted scoring.
    
    Attributes:
        SIGNAL_LEVELS: Mapping of score ranges to signal names
    """
    
    SIGNAL_LEVELS = {
        "STRONG_BUY": (SignalConfig.STRONG_BUY_THRESHOLD, 10),
        "BUY": (SignalConfig.BUY_THRESHOLD, SignalConfig.STRONG_BUY_THRESHOLD - 1),
        "HOLD": (-1, 1),
        "SELL": (SignalConfig.SELL_THRESHOLD, -SignalConfig.BUY_THRESHOLD),
        "STRONG_SELL": (-10, SignalConfig.STRONG_SELL_THRESHOLD),
    }
    
    def __init__(self):
        """Initialize the signal generator with configured weights."""
        self.weights = SignalConfig.WEIGHTS
    
    def calculate_score(self, indicators: Dict) -> int:
        """
        Calculate composite signal score from technical indicators.
        
        Score ranges from -10 to +10:
        - Positive scores indicate bullish signals
        - Negative scores indicate bearish signals
        - Zero/near-zero indicates neutral/hold signals
        
        Scoring logic:
        - RSI < 30: +2 (oversold)
        - RSI > 70: -2 (overbought)
        - MACD > Signal: +1 (bullish)
        - MACD < Signal: -1 (bearish)
        - Price > MA20: +1
        - Price < MA20: -1
        - MA20 > MA50: +1 (uptrend)
        - MA20 < MA50: -1 (downtrend)
        - BB lower touch: +1 (oversold)
        - BB upper touch: -1 (overbought)
        - Volume spike (>3x avg): +1 if price up, -1 if price down
        - Stochastic RSI < 20: +1
        - Stochastic RSI > 80: -1
        
        Args:
            indicators: Dictionary containing technical indicator values
                Expected keys: rsi, macd, macd_signal, price, ma20, ma50,
                               bb_upper, bb_lower, volume, avg_volume,
                               stoch_rsi
        
        Returns:
            Score as integer between -10 and 10
        """
        score = 0
        
        # RSI Analysis (max ±2)
        if "rsi" in indicators and indicators["rsi"] is not None:
            rsi = indicators["rsi"]
            if not np.isnan(rsi):
                if rsi < 30:  # Oversold
                    score += self.weights.get("rsi_oversold", 2)
                elif rsi > 70:  # Overbought
                    score += self.weights.get("rsi_overbought", -2)
        
        # MACD Analysis (max ±1)
        if "macd" in indicators and "macd_signal" in indicators:
            macd = indicators.get("macd")
            macd_signal = indicators.get("macd_signal")
            if macd is not None and macd_signal is not None:
                if not np.isnan(macd) and not np.isnan(macd_signal):
                    if macd > macd_signal:  # Bullish
                        score += self.weights.get("macd_bullish", 1)
                    elif macd < macd_signal:  # Bearish
                        score += self.weights.get("macd_bearish", -1)
        
        # Price vs MA20 (max ±1)
        if "price" in indicators and "ma20" in indicators:
            price = indicators.get("price")
            ma20 = indicators.get("ma20")
            if price is not None and ma20 is not None:
                if not np.isnan(price) and not np.isnan(ma20):
                    if price > ma20:
                        score += self.weights.get("price_above_ma20", 1)
                    elif price < ma20:
                        score += self.weights.get("price_below_ma20", -1)
        
        # MA20 vs MA50 (max ±1) - Trend indicator
        if "ma20" in indicators and "ma50" in indicators:
            ma20 = indicators.get("ma20")
            ma50 = indicators.get("ma50")
            if ma20 is not None and ma50 is not None:
                if not np.isnan(ma20) and not np.isnan(ma50):
                    if ma20 > ma50:  # Uptrend
                        score += self.weights.get("ma20_above_ma50", 1)
                    elif ma20 < ma50:  # Downtrend
                        score += self.weights.get("ma20_below_ma50", -1)
        
        # Bollinger Bands Analysis (max ±1)
        if "price" in indicators and "bb_upper" in indicators and "bb_lower" in indicators:
            price = indicators.get("price")
            bb_upper = indicators.get("bb_upper")
            bb_lower = indicators.get("bb_lower")
            if all(v is not None for v in [price, bb_upper, bb_lower]):
                if not any(np.isnan(v) for v in [price, bb_upper, bb_lower]):
                    # Touch lower band (oversold)
                    if price <= bb_lower:
                        score += self.weights.get("bb_lower_touch", 1)
                    # Touch upper band (overbought)
                    elif price >= bb_upper:
                        score += self.weights.get("bb_upper_touch", -1)
        
        # Volume Spike Analysis (max ±1)
        if "volume" in indicators and "avg_volume" in indicators and "price" in indicators:
            volume = indicators.get("volume")
            avg_volume = indicators.get("avg_volume")
            price = indicators.get("price")
            prev_price = indicators.get("prev_price")
            
            if all(v is not None for v in [volume, avg_volume]):
                if not any(np.isnan(v) for v in [volume, avg_volume]) and avg_volume > 0:
                    volume_ratio = volume / avg_volume
                    if volume_ratio > 3:  # Volume spike (>3x average)
                        if prev_price is not None and not np.isnan(prev_price):
                            if price is not None and not np.isnan(price):
                                if price > prev_price:  # Price up on high volume
                                    score += self.weights.get("volume_spike_up", 1)
                                elif price < prev_price:  # Price down on high volume
                                    score += self.weights.get("volume_spike_down", -1)
        
        # Stochastic RSI Analysis (max ±1)
        if "stoch_rsi" in indicators and indicators["stoch_rsi"] is not None:
            stoch_rsi = indicators["stoch_rsi"]
            if not np.isnan(stoch_rsi):
                if stoch_rsi < 20:  # Oversold
                    score += self.weights.get("stoch_oversold", 1)
                elif stoch_rsi > 80:  # Overbought
                    score += self.weights.get("stoch_overbought", -1)
        
        # Clamp score to valid range [-10, 10]
        return max(-10, min(10, int(score)))
    
    def get_signal(self, score: int) -> str:
        """
        Convert score to signal name.
        
        Signal mapping:
        - Score >= 4: STRONG_BUY
        - Score 2-3: BUY
        - Score -1 to 1: HOLD
        - Score -3 to -2: SELL
        - Score <= -4: STRONG_SELL
        
        Args:
            score: Integer score between -10 and 10
        
        Returns:
            Signal name as string (STRONG_BUY, BUY, HOLD, SELL, STRONG_SELL)
        """
        if score >= SignalConfig.STRONG_BUY_THRESHOLD:
            return "STRONG_BUY"
        elif score >= SignalConfig.BUY_THRESHOLD:
            return "BUY"
        elif score > SignalConfig.SELL_THRESHOLD:
            return "HOLD"
        elif score >= SignalConfig.STRONG_SELL_THRESHOLD:
            return "SELL"
        else:
            return "STRONG_SELL"
    
    def _generate_reasons(self, indicators: Dict, score: int) -> List[str]:
        """
        Generate human-readable reasons for the signal.
        
        Args:
            indicators: Dictionary of indicator values
            score: Calculated score
        
        Returns:
            List of reason strings explaining the signal
        """
        reasons = []
        
        # RSI reasons
        if "rsi" in indicators and indicators["rsi"] is not None:
            rsi = indicators["rsi"]
            if not np.isnan(rsi):
                if rsi < 30:
                    reasons.append(f"RSI oversold at {rsi:.2f}")
                elif rsi > 70:
                    reasons.append(f"RSI overbought at {rsi:.2f}")
                else:
                    reasons.append(f"RSI neutral at {rsi:.2f}")
        
        # MACD reasons
        if "macd" in indicators and "macd_signal" in indicators:
            macd = indicators.get("macd")
            macd_signal = indicators.get("macd_signal")
            if macd is not None and macd_signal is not None:
                if not np.isnan(macd) and not np.isnan(macd_signal):
                    if macd > macd_signal:
                        reasons.append("MACD bullish (above signal)")
                    elif macd < macd_signal:
                        reasons.append("MACD bearish (below signal)")
        
        # Price vs Moving Average reasons
        if "price" in indicators and "ma20" in indicators:
            price = indicators.get("price")
            ma20 = indicators.get("ma20")
            if price is not None and ma20 is not None:
                if not np.isnan(price) and not np.isnan(ma20):
                    if price > ma20:
                        reasons.append(f"Price above MA20 ({price:.2f} > {ma20:.2f})")
                    elif price < ma20:
                        reasons.append(f"Price below MA20 ({price:.2f} < {ma20:.2f})")
        
        # Trend reasons
        if "ma20" in indicators and "ma50" in indicators:
            ma20 = indicators.get("ma20")
            ma50 = indicators.get("ma50")
            if ma20 is not None and ma50 is not None:
                if not np.isnan(ma20) and not np.isnan(ma50):
                    if ma20 > ma50:
                        reasons.append("Uptrend (MA20 > MA50)")
                    elif ma20 < ma50:
                        reasons.append("Downtrend (MA20 < MA50)")
        
        # Bollinger Bands reasons
        if "price" in indicators and "bb_upper" in indicators and "bb_lower" in indicators:
            price = indicators.get("price")
            bb_upper = indicators.get("bb_upper")
            bb_lower = indicators.get("bb_lower")
            if all(v is not None for v in [price, bb_upper, bb_lower]):
                if not any(np.isnan(v) for v in [price, bb_upper, bb_lower]):
                    if price <= bb_lower:
                        reasons.append(f"Price at Bollinger Band lower bound")
                    elif price >= bb_upper:
                        reasons.append(f"Price at Bollinger Band upper bound")
        
        # Volume spike reasons
        if "volume" in indicators and "avg_volume" in indicators:
            volume = indicators.get("volume")
            avg_volume = indicators.get("avg_volume")
            if all(v is not None for v in [volume, avg_volume]) and avg_volume > 0:
                if not any(np.isnan(v) for v in [volume, avg_volume]):
                    volume_ratio = volume / avg_volume
                    if volume_ratio > 3:
                        if indicators.get("price") is not None and indicators.get("prev_price") is not None:
                            price = indicators.get("price")
                            prev_price = indicators.get("prev_price")
                            if not any(np.isnan(v) for v in [price, prev_price]):
                                if price > prev_price:
                                    reasons.append(f"Volume spike {volume_ratio:.2f}x avg on price increase")
                                elif price < prev_price:
                                    reasons.append(f"Volume spike {volume_ratio:.2f}x avg on price decrease")
        
        # Stochastic RSI reasons
        if "stoch_rsi" in indicators and indicators["stoch_rsi"] is not None:
            stoch_rsi = indicators["stoch_rsi"]
            if not np.isnan(stoch_rsi):
                if stoch_rsi < 20:
                    reasons.append(f"Stochastic RSI oversold at {stoch_rsi:.2f}")
                elif stoch_rsi > 80:
                    reasons.append(f"Stochastic RSI overbought at {stoch_rsi:.2f}")
        
        return reasons if reasons else ["No strong indicator signals"]
    
    def calculate_confidence(self, score: int) -> float:
        """
        Calculate confidence level based on absolute score magnitude.
        
        Confidence = abs(score) / 10 (0.0 to 1.0)
        - 0.0 = No confidence (neutral signal)
        - 1.0 = Maximum confidence (strong signal)
        
        Args:
            score: Score between -10 and 10
        
        Returns:
            Confidence as float between 0.0 and 1.0
        """
        return round(abs(score) / 10, 2)
    
    def generate_full_signal(self, symbol: str, indicators: Dict) -> Dict:
        """
        Generate a complete signal with all metadata.
        
        Args:
            symbol: Trading symbol (e.g., 'BTC/USDT')
            indicators: Dictionary of technical indicator values
        
        Returns:
            Dictionary containing:
            {
                'symbol': str,
                'score': int (-10 to +10),
                'signal': str (STRONG_BUY, BUY, HOLD, SELL, STRONG_SELL),
                'confidence': float (0.0 to 1.0),
                'reasons': list[str]
            }
        """
        score = self.calculate_score(indicators)
        signal = self.get_signal(score)
        confidence = self.calculate_confidence(score)
        reasons = self._generate_reasons(indicators, score)
        
        return {
            "symbol": symbol,
            "score": score,
            "signal": signal,
            "confidence": confidence,
            "reasons": reasons,
        }
