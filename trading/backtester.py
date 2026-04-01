"""Backtester module for historical strategy testing and analysis."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List
import math

import numpy as np

from data.database import Database
from analysis.technical import TechnicalIndicators
from trading.paper_trading import PaperTradingEngine


class Backtester:
    """Runs backtests on historical data and analyzes strategy performance."""

    def __init__(self) -> None:
        self.historical_data: Dict[str, List[Dict[str, Any]]] = {}
        self.results: Dict[str, Any] = {}

    def load_historical_data(self, symbols: list, start_date: str, end_date: str) -> None:
        """
        Load historical OHLCV data for backtesting.
        """
        start_ts = int(datetime.fromisoformat(start_date).timestamp())
        end_ts = int(datetime.fromisoformat(end_date).timestamp())
        if end_ts <= start_ts:
            raise ValueError("end_date must be later than start_date")

        loaded: Dict[str, List[Dict[str, Any]]] = {}
        for symbol in symbols:
            rows = Database.get_candles(symbol=symbol, timeframe="1h", limit=100000, exchange="binance")
            # DB returns desc; backtest needs asc.
            rows = sorted(rows, key=lambda x: x["timestamp"])
            filtered = [r for r in rows if start_ts <= int(r["timestamp"]) <= end_ts]
            loaded[symbol] = filtered

        self.historical_data = loaded

    def run_backtest(self, strategy, initial_capital: float) -> dict:
        """
        Run backtest of a strategy on loaded historical data.
        """
        if initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        if not self.historical_data:
            raise ValueError("Historical data is empty. Run load_historical_data first.")

        paper = PaperTradingEngine()
        paper.initialize_portfolio(initial_capital)
        ti = TechnicalIndicators()
        equity_curve: List[Dict[str, Any]] = []

        for symbol, candles in self.historical_data.items():
            if len(candles) < 60:
                continue

            closes = np.array([float(c["close"]) for c in candles], dtype=float)
            highs = np.array([float(c["high"]) for c in candles], dtype=float)
            lows = np.array([float(c["low"]) for c in candles], dtype=float)
            volumes = np.array([float(c["volume"]) for c in candles], dtype=float)
            indicators = ti.calculate_all(closes, highs, lows, volumes)

            for i in range(60, len(candles)):
                price = float(candles[i]["close"])
                paper.update_portfolio({symbol: price})

                signal_payload = strategy.analyze(
                    market_data={
                        "symbol": symbol,
                        "open": float(candles[i]["open"]),
                        "high": float(candles[i]["high"]),
                        "low": float(candles[i]["low"]),
                        "close": price,
                        "volume": float(candles[i]["volume"]),
                        "timestamp": int(candles[i]["timestamp"]),
                    },
                    indicators={
                        "rsi": float(indicators["rsi"][i]) if i < len(indicators["rsi"]) else math.nan,
                        "macd": float(indicators["macd"][i]) if i < len(indicators["macd"]) else math.nan,
                        "macd_signal": float(indicators["macd_signal"][i]) if i < len(indicators["macd_signal"]) else math.nan,
                        "ema_9": float(indicators["ema_9"][i]) if i < len(indicators["ema_9"]) else math.nan,
                        "ema_21": float(indicators["ema_21"][i]) if i < len(indicators["ema_21"]) else math.nan,
                    },
                )

                signal = str(signal_payload.get("signal", "HOLD")).upper()
                confidence = float(signal_payload.get("confidence", 0.0))
                if confidence < 0.5:
                    signal = "HOLD"

                if signal == "BUY":
                    # Conservative fixed 5% position sizing for stub.
                    qty = (paper.get_portfolio_value() * 0.05) / price
                    if qty > 0:
                        paper.execute_trade({"symbol": symbol, "side": "buy", "quantity": qty, "price": price})
                elif signal == "SELL":
                    pos = paper.positions.get(symbol, {})
                    qty = float(pos.get("quantity", 0.0))
                    if qty > 0:
                        paper.execute_trade({"symbol": symbol, "side": "sell", "quantity": qty, "price": price})

                equity_curve.append(
                    {
                        "timestamp": int(candles[i]["timestamp"]),
                        "symbol": symbol,
                        "equity": paper.get_portfolio_value(),
                    }
                )

        self.results = {
            "trades": list(paper.trades),
            "equity_curve": equity_curve,
            "metrics": self._calculate_metrics_from_results(paper.trades, equity_curve, initial_capital, paper),
        }
        return self.results

    def _calculate_metrics_from_results(
        self,
        trades: List[Dict[str, Any]],
        equity_curve: List[Dict[str, Any]],
        initial_capital: float,
        paper: PaperTradingEngine,
    ) -> Dict[str, float]:
        if not equity_curve:
            return {
                "sharpe_ratio": 0.0,
                "max_drawdown": 0.0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "total_return": 0.0,
            }

        equity = np.array([float(p["equity"]) for p in equity_curve], dtype=float)
        returns = np.diff(equity) / np.where(equity[:-1] == 0, 1, equity[:-1])
        returns = returns[np.isfinite(returns)]

        if len(returns) > 1 and np.std(returns) > 0:
            sharpe_ratio = float((np.mean(returns) / np.std(returns)) * np.sqrt(24 * 365))
        else:
            sharpe_ratio = 0.0

        peak = np.maximum.accumulate(equity)
        dd = np.where(peak == 0, 0, (peak - equity) / peak)
        max_drawdown = float(np.nanmax(dd)) if len(dd) else 0.0

        perf = paper.get_performance_metrics()
        total_return = (float(equity[-1]) - initial_capital) / initial_capital if initial_capital > 0 else 0.0

        return {
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown,
            "win_rate": float(perf.get("win_rate", 0.0)),
            "profit_factor": float(perf.get("profit_factor", 0.0)),
            "total_return": total_return,
        }

    def calculate_metrics(self) -> dict:
        """
        Calculate comprehensive performance metrics from backtest results.
        """
        if not self.results:
            return {
                "sharpe_ratio": 0.0,
                "max_drawdown": 0.0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "total_return": 0.0,
            }
        return dict(self.results.get("metrics", {}))

    def plot_results(self) -> None:
        """
        Generate visualization plots of backtest results.

        If matplotlib is not installed, raises ImportError explicitly.
        """
        if not self.results or not self.results.get("equity_curve"):
            raise ValueError("No backtest results available to plot")

        try:
            import matplotlib.pyplot as plt
        except ImportError as exc:
            raise ImportError("matplotlib is required for plotting results") from exc

        equity_curve = self.results["equity_curve"]
        x = [p["timestamp"] for p in equity_curve]
        y = [p["equity"] for p in equity_curve]

        plt.figure(figsize=(10, 4))
        plt.plot(x, y, label="Equity")
        plt.title("Backtest Equity Curve")
        plt.xlabel("Timestamp")
        plt.ylabel("Equity")
        plt.legend()
        plt.tight_layout()
        plt.show()
