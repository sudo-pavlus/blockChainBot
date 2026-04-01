# Autonomous Cryptocurrency Analysis & Trading Bot

A fully automated cryptocurrency market intelligence system that aggregates market data, computes technical indicators, monitors on-chain activity, analyzes sentiment, and delivers AI-powered analysis via Telegram.

## Features

### Phase 1 — Intelligence Layer (Current)
- **Multi-Exchange Data**: Real-time OHLCV from Binance, Coinbase, Kraken via CCXT
- **Technical Analysis**: RSI, MACD, Bollinger Bands, Stochastic RSI, ATR, OBV, Fibonacci levels
- **On-Chain Intelligence**: Whale movements, exchange flows, network metrics (free APIs)
- **Sentiment Analysis**: Reddit, RSS feeds, Fear & Greed Index
- **AI Commentary**: Claude-powered analysis with signal memory
- **Telegram Delivery**: Scheduled briefings and real-time alerts

### Phase 2 — Autonomous Trading (Planned)
- Strategy engine with multiple configurable strategies
- Risk management with position sizing and stop-loss
- Order execution via exchange APIs
- Backtesting framework
- Paper trading mode

## Quick Start

### Prerequisites
- Python 3.12+
- Ubuntu 24.04 (or compatible Linux)

### Installation

```bash
# Clone and enter directory
cd blockChainBot

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Initialize database
python scripts/setup_db.py

# Fetch historical data
python scripts/fetch_historical.py

# Run the bot
python scripts/run_bot.py
```

## Configuration

All configuration is done via environment variables. See `.env.example` for all options.

### Required API Keys
- **Exchanges**: At least one of Binance, Coinbase, or Kraken (for real-time data)
- **Anthropic**: For AI-powered analysis
- **Telegram**: For notifications
- **Reddit**: For sentiment analysis (optional but recommended)

## Project Structure

```
blockChainBot/
├── config/           # Configuration and settings
├── data/             # Data fetching and storage
├── analysis/         # Technical analysis and AI
├── notifications/    # Telegram bot
├── trading/          # Phase 2: Trading engine (stubbed)
├── schedulers/       # Job scheduling
├── state/            # Signal and alert state
├── scripts/          # Entry points
└── tests/            # Unit tests
```

## Tracked Cryptocurrencies

By default, tracks the top 20 by market cap:
BTC, ETH, BNB, SOL, XRP, USDC, ADA, AVAX, DOGE, DOT, TRX, LINK, TON, MATIC, SHIB, LTC, BCH, UNI, ATOM, XMR

## Technical Indicators

| Indicator | Description |
|-----------|-------------|
| RSI (14) | Relative Strength Index — momentum oscillator |
| MACD (12/26/9) | Trend-following momentum indicator |
| Bollinger Bands | Volatility bands around moving average |
| Stochastic RSI | RSI applied to itself for sensitivity |
| ATR (14) | Average True Range — volatility measure |
| OBV | On-Balance Volume — volume/price divergence |
| Fibonacci | Dynamic support/resistance levels |

## Signal Scoring

```
Score ≥ +4  → STRONG BUY
Score +2/+3 → BUY
Score -1/+1 → HOLD
Score -2/-3 → SELL
Score ≤ -4  → STRONG SELL
```

## Costs

| Component | Monthly Cost |
|-----------|-------------|
| Exchange APIs | $0 (public endpoints) |
| Reddit API | $0 (free tier) |
| RSS feeds | $0 |
| On-chain APIs | $0 (free tier) |
| Claude API | ~$5-10 |
| **Total** | **~$5-10/month** |

## License

Private use only. Not financial advice.

## Disclaimer

This system does not constitute financial advice. Cryptocurrency trading involves substantial risk of loss. Past performance does not guarantee future results.
