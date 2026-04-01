"""Risk Manager module for position sizing and trade validation."""

from __future__ import annotations

from typing import Any, Dict, Optional


class RiskManager:
    """Manages position sizing, trade validation, and risk controls."""

    def __init__(self, max_position_pct: float = 0.20) -> None:
        """
        Initialize risk manager.

        Args:
            max_position_pct: Maximum position size relative to portfolio value.
                Accepts decimal (0.20) or percent style (20).
        """
        self.max_position_pct = self._normalize_ratio(max_position_pct)
        self.high_water_mark: Optional[float] = None

    @staticmethod
    def _normalize_ratio(value: float) -> float:
        """Normalize decimal/percent value to decimal ratio (0..1)."""
        if value <= 0:
            raise ValueError(f"Value must be positive, got {value}")
        if value > 1:
            if value > 100:
                raise ValueError(f"Percent value too large: {value}")
            return value / 100.0
        return value

    def calculate_position_size(self, capital: float, risk_pct: float, stop_loss_pct: float) -> float:
        """
        Calculate optimal position size based on account risk and stop loss.

        Args:
            capital: Total trading capital available
            risk_pct: Percentage of capital to risk per trade (e.g., 0.02 for 2%)
            stop_loss_pct: Stop loss percentage from entry (e.g., 0.05 for 5%)

        Returns:
            Position notional (base currency amount) to allocate.
        """
        if capital <= 0:
            raise ValueError(f"Capital must be positive, got {capital}")

        risk_ratio = self._normalize_ratio(risk_pct)
        stop_ratio = self._normalize_ratio(stop_loss_pct)

        risk_amount = capital * risk_ratio
        # Position notional that would lose `risk_amount` at given stop distance.
        position_notional = risk_amount / stop_ratio

        # Never exceed available capital.
        return max(0.0, min(position_notional, capital))

    def validate_trade(self, trade: dict, portfolio: dict) -> bool:
        """
        Validate if a trade meets risk management criteria.

        Expected trade fields:
        - symbol, side (buy/sell), quantity, entry_price

        Expected portfolio fields (best effort):
        - cash, positions, total_value, max_position_pct, max_drawdown_pct
        """
        required = ("symbol", "side", "quantity", "entry_price")
        if not all(field in trade for field in required):
            return False

        side = str(trade["side"]).lower()
        if side not in ("buy", "sell"):
            return False

        quantity = float(trade["quantity"])
        entry_price = float(trade["entry_price"])
        if quantity <= 0 or entry_price <= 0:
            return False

        notional = quantity * entry_price

        positions = portfolio.get("positions", {}) or {}
        cash = float(portfolio.get("cash", portfolio.get("available_cash", 0.0)) or 0.0)

        # Infer total value if not provided.
        total_value = portfolio.get("total_value")
        if total_value is None:
            total_value = cash
            for pos in positions.values():
                q = float(pos.get("quantity", 0.0))
                p = float(pos.get("current_price", pos.get("avg_price", 0.0)))
                total_value += q * p
        total_value = float(total_value)

        # Per-position cap.
        max_pos_pct = self._normalize_ratio(portfolio.get("max_position_pct", self.max_position_pct))
        if total_value > 0 and (notional / total_value) > max_pos_pct:
            return False

        # Side-specific checks.
        symbol = str(trade["symbol"])
        if side == "buy":
            # Require enough cash.
            if notional > cash:
                return False
        else:  # sell
            current_qty = float(positions.get(symbol, {}).get("quantity", 0.0))
            if quantity > current_qty:
                return False

        # Optional drawdown guard.
        max_dd = portfolio.get("max_drawdown_pct")
        if max_dd is not None and not self.check_drawdown(total_value, float(max_dd)):
            return False

        return True

    def check_drawdown(self, portfolio_value: float, max_drawdown_pct: float) -> bool:
        """
        Check if current drawdown exceeds maximum allowed drawdown.

        Tracks high-water mark internally.
        """
        if portfolio_value <= 0:
            return False

        max_dd_ratio = self._normalize_ratio(max_drawdown_pct)

        if self.high_water_mark is None:
            self.high_water_mark = portfolio_value
            return True

        if portfolio_value > self.high_water_mark:
            self.high_water_mark = portfolio_value
            return True

        drawdown = (self.high_water_mark - portfolio_value) / self.high_water_mark
        return drawdown <= max_dd_ratio

    def set_stop_loss(self, entry_price: float, atr: float, multiplier: float) -> float:
        """
        Calculate stop loss price based on ATR (Average True Range).

        Assumes long position. For short setups, caller should invert logic upstream.
        """
        if entry_price <= 0:
            raise ValueError(f"Entry price must be positive, got {entry_price}")
        if atr < 0:
            raise ValueError(f"ATR must be non-negative, got {atr}")
        if multiplier <= 0:
            raise ValueError(f"Multiplier must be positive, got {multiplier}")

        distance = atr * multiplier
        # Guard against zero-distance stop for tiny ATR readings.
        if distance <= 0:
            distance = entry_price * 0.001

        stop_loss = entry_price - distance
        return max(stop_loss, 0.00000001)

    def set_take_profit(self, entry_price: float, risk_reward_ratio: float, stop_loss: float) -> float:
        """
        Calculate take profit price based on risk-reward ratio.

        If stop_loss < entry_price -> treated as long.
        If stop_loss > entry_price -> treated as short.
        """
        if entry_price <= 0 or stop_loss <= 0:
            raise ValueError("Entry price and stop loss must be positive")
        if risk_reward_ratio <= 0:
            raise ValueError(f"Risk reward ratio must be positive, got {risk_reward_ratio}")

        risk_distance = abs(entry_price - stop_loss)
        if risk_distance == 0:
            raise ValueError("Stop loss cannot equal entry price")

        if stop_loss < entry_price:
            # Long trade
            return entry_price + (risk_distance * risk_reward_ratio)
        # Short trade
        return entry_price - (risk_distance * risk_reward_ratio)
