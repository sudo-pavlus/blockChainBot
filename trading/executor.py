"""Order Execution module for placing and managing orders."""

from __future__ import annotations

from datetime import datetime
from typing import Dict
import uuid


class OrderExecutor:
    """
    Executes orders on trading venues and manages order lifecycle.

    Current implementation is an in-process execution simulator (paper/execution stub),
    designed to provide deterministic behavior until live exchange wiring is added.
    """

    def __init__(self) -> None:
        self._orders: Dict[str, dict] = {}

    @staticmethod
    def _validate_side(side: str) -> str:
        side_normalized = side.lower()
        if side_normalized not in ("buy", "sell"):
            raise ValueError(f"Invalid side '{side}'. Use 'buy' or 'sell'.")
        return side_normalized

    @staticmethod
    def _validate_positive(name: str, value: float) -> float:
        value = float(value)
        if value <= 0:
            raise ValueError(f"{name} must be positive, got {value}")
        return value

    def _new_order_id(self) -> str:
        return f"ord_{uuid.uuid4().hex[:16]}"

    def place_market_order(self, symbol: str, side: str, quantity: float) -> dict:
        """
        Place a market order to execute immediately at best available price.

        Since this module is exchange-agnostic for now, `filled_price` is set to None
        and should be enriched by a market data source in higher-level orchestration.
        """
        side = self._validate_side(side)
        quantity = self._validate_positive("quantity", quantity)

        order_id = self._new_order_id()
        order = {
            "order_id": order_id,
            "symbol": symbol,
            "type": "market",
            "side": side,
            "status": "filled",
            "quantity": quantity,
            "filled_quantity": quantity,
            "remaining": 0.0,
            "filled_price": None,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        self._orders[order_id] = order
        return order

    def place_limit_order(self, symbol: str, side: str, quantity: float, price: float) -> dict:
        """
        Place a limit order to execute at specified price or better.
        """
        side = self._validate_side(side)
        quantity = self._validate_positive("quantity", quantity)
        price = self._validate_positive("price", price)

        order_id = self._new_order_id()
        order = {
            "order_id": order_id,
            "symbol": symbol,
            "type": "limit",
            "side": side,
            "status": "open",
            "quantity": quantity,
            "filled_quantity": 0.0,
            "remaining": quantity,
            "limit_price": price,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        self._orders[order_id] = order
        return order

    def place_stop_order(self, symbol: str, side: str, quantity: float, stop_price: float) -> dict:
        """
        Place a stop order that triggers at specified price.
        """
        side = self._validate_side(side)
        quantity = self._validate_positive("quantity", quantity)
        stop_price = self._validate_positive("stop_price", stop_price)

        order_id = self._new_order_id()
        order = {
            "order_id": order_id,
            "symbol": symbol,
            "type": "stop",
            "side": side,
            "status": "open",
            "quantity": quantity,
            "filled_quantity": 0.0,
            "remaining": quantity,
            "stop_price": stop_price,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        self._orders[order_id] = order
        return order

    def cancel_order(self, order_id: str) -> bool:
        """
        Cancel an open order.
        """
        order = self._orders.get(order_id)
        if not order:
            return False
        if order.get("status") in ("filled", "cancelled", "rejected"):
            return False

        order["status"] = "cancelled"
        order["updated_at"] = datetime.utcnow().isoformat()
        return True

    def get_order_status(self, order_id: str) -> dict:
        """
        Get current status of an order.
        """
        order = self._orders.get(order_id)
        if not order:
            return {
                "order_id": order_id,
                "status": "not_found",
                "filled_quantity": 0.0,
                "remaining": 0.0,
            }
        return dict(order)
