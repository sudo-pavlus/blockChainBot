"""Paper Trading Engine for simulating trades in a virtual portfolio."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, Any, List
import uuid


class PaperTradingEngine:
    """Simulates trading activity without using real capital."""

    def __init__(self) -> None:
        self.cash: float = 0.0
        self.positions: Dict[str, Dict[str, float]] = {}
        self.market_prices: Dict[str, float] = {}
        self.trades: List[Dict[str, Any]] = []
        self.initial_capital: float = 0.0
        self.realized_pnl: float = 0.0

    def initialize_portfolio(self, starting_capital: float) -> None:
        """
        Initialize the paper trading portfolio with starting capital.
        """
        starting_capital = float(starting_capital)
        if starting_capital <= 0:
            raise ValueError("starting_capital must be positive")

        self.cash = starting_capital
        self.initial_capital = starting_capital
        self.positions = {}
        self.market_prices = {}
        self.trades = []
        self.realized_pnl = 0.0

    def execute_trade(self, trade: dict) -> dict:
        """
        Execute a simulated trade in the paper portfolio.
        """
        required = ("symbol", "side", "quantity", "price")
        if not all(k in trade for k in required):
            raise ValueError(f"Trade must include {required}")

        symbol = str(trade["symbol"])
        side = str(trade["side"]).lower()
        quantity = float(trade["quantity"])
        price = float(trade["price"])

        if side not in ("buy", "sell"):
            raise ValueError("side must be 'buy' or 'sell'")
        if quantity <= 0 or price <= 0:
            raise ValueError("quantity and price must be positive")

        notional = quantity * price
        fee_rate = float(trade.get("fee_rate", 0.001))  # 0.1% default
        fees = notional * fee_rate

        position = self.positions.get(symbol, {"quantity": 0.0, "avg_price": 0.0})
        status = "filled"

        if side == "buy":
            total_cost = notional + fees
            if total_cost > self.cash:
                status = "rejected"
            else:
                new_qty = position["quantity"] + quantity
                if new_qty > 0:
                    new_avg = ((position["quantity"] * position["avg_price"]) + notional) / new_qty
                else:
                    new_avg = 0.0
                self.positions[symbol] = {"quantity": new_qty, "avg_price": new_avg}
                self.cash -= total_cost
        else:  # sell
            if quantity > position["quantity"]:
                status = "rejected"
            else:
                proceeds = notional - fees
                realized = (price - position["avg_price"]) * quantity
                self.realized_pnl += realized
                self.cash += proceeds
                remaining_qty = position["quantity"] - quantity
                if remaining_qty > 0:
                    self.positions[symbol] = {"quantity": remaining_qty, "avg_price": position["avg_price"]}
                else:
                    self.positions.pop(symbol, None)

        result = {
            "trade_id": f"pt_{uuid.uuid4().hex[:12]}",
            "status": status,
            "symbol": symbol,
            "side": side,
            "requested_quantity": quantity,
            "filled_quantity": quantity if status == "filled" else 0.0,
            "price": price,
            "notional": notional,
            "fees": fees if status == "filled" else 0.0,
            "timestamp": datetime.utcnow().isoformat(),
        }
        self.trades.append(result)
        return result

    def update_portfolio(self, market_prices: dict) -> None:
        """
        Update portfolio with current market prices for unrealized P&L calculation.
        """
        for symbol, price in market_prices.items():
            p = float(price)
            if p > 0:
                self.market_prices[str(symbol)] = p

    def get_portfolio_value(self) -> float:
        """
        Get current total portfolio value including cash and positions.
        """
        total = self.cash
        for symbol, pos in self.positions.items():
            mark = self.market_prices.get(symbol, pos["avg_price"])
            total += pos["quantity"] * mark
        return float(total)

    def get_performance_metrics(self) -> dict:
        """
        Get performance metrics of the paper trading session.
        """
        filled_trades = [t for t in self.trades if t["status"] == "filled"]
        closed_sell_trades = [t for t in filled_trades if t["side"] == "sell"]

        # Approximate win/loss at sell-trade level from realized pnl deltas.
        wins = 0
        losses = 0
        gross_profit = 0.0
        gross_loss = 0.0

        # Recompute per-sell realized for metrics.
        # We can infer from current ledger by replaying executed trades.
        # Keep this simple and deterministic.
        replay_positions: Dict[str, Dict[str, float]] = {}
        for t in filled_trades:
            sym = t["symbol"]
            qty = t["filled_quantity"]
            px = t["price"]
            pos = replay_positions.get(sym, {"quantity": 0.0, "avg_price": 0.0})
            if t["side"] == "buy":
                nq = pos["quantity"] + qty
                pos["avg_price"] = ((pos["quantity"] * pos["avg_price"]) + (qty * px)) / nq if nq > 0 else 0.0
                pos["quantity"] = nq
                replay_positions[sym] = pos
            else:
                if qty <= pos["quantity"] and qty > 0:
                    pnl = (px - pos["avg_price"]) * qty
                    if pnl >= 0:
                        wins += 1
                        gross_profit += pnl
                    else:
                        losses += 1
                        gross_loss += abs(pnl)
                    pos["quantity"] -= qty
                    if pos["quantity"] <= 0:
                        replay_positions.pop(sym, None)
                    else:
                        replay_positions[sym] = pos

        total_trades = len(filled_trades)
        total_return = (
            (self.get_portfolio_value() - self.initial_capital) / self.initial_capital
            if self.initial_capital > 0
            else 0.0
        )
        win_rate = (wins / len(closed_sell_trades)) if closed_sell_trades else 0.0
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)

        return {
            "initial_capital": self.initial_capital,
            "current_value": self.get_portfolio_value(),
            "cash": self.cash,
            "realized_pnl": self.realized_pnl,
            "total_return": total_return,
            "total_trades": total_trades,
            "closed_trades": len(closed_sell_trades),
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "open_positions": len(self.positions),
        }
