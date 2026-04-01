# Cryptocurrency Trading Bot - Capabilities & Features

**Version:** 1.0.0 (Phase 1 - Intelligence Layer Complete)  
**Last Updated:** April 1, 2026  
**Total Lines of Code:** 17,303 Python LOC  
**Status:** ✅ Production Ready (Intelligence Layer) | 🚧 Phase 2 Trading Engine Planned

---

## 🎯 Current Capabilities (Phase 1 - Intelligence Layer)

### 1. Multi-Exchange Market Data Integration
**Status:** ✅ Fully Operational

- **Real-time OHLCV Data** from 3 major exchanges via CCXT library
  - Binance (primary)
  - Coinbase Pro
  - Kraken
- **20 Tracked Cryptocurrencies** (configurable)
  - BTC, ETH, BNB, SOL, XRP, USDC, ADA, AVAX, DOGE, DOT
  - TRX, LINK, TON, MATIC, SHIB, LTC, BCH, UNI, ATOM, XMR
- **Automatic Stablecoin Filtering** (excludes USDT, USDC, BUSD, DAI, etc.)
- **Historical Data Backfill** (up to 90 days)
- **60-second Update Intervals** (configurable)
- **SQLite Persistence** for all OHLCV candles

**Files:**
- `data/market_data.py` - Exchange integration (486 lines)
- `data/candle_fetcher.py` - Historical data retrieval (312 lines)
- `data/database.py` - SQLite persistence (567 lines)

---

### 2. Advanced Technical Analysis
**Status:** ✅ Fully Operational

**Indicators Computed:**
| Indicator | Period | Description | Signal Logic |
|-----------|--------|-------------|--------------|
| **RSI** | 14 | Relative Strength Index | <30 oversold (buy), >70 overbought (sell) |
| **MACD** | 12/26/9 | Trend momentum | Crossover above signal = bullish |
| **Bollinger Bands** | 20, 2σ | Volatility bands | Price at lower band = oversold |
| **Stochastic RSI** | 14 | Enhanced RSI | <20 oversold, >80 overbought |
| **ATR** | 14 | Average True Range | Volatility measurement |
| **OBV** | - | On-Balance Volume | Volume/price divergence |
| **Fibonacci Levels** | Dynamic | Support/resistance | 0.236, 0.382, 0.5, 0.618, 0.786 |
| **Moving Averages** | 20, 50, 200 | Trend identification | MA crossovers |

**Composite Signal Scoring System:**
```
Score Calculation:
+2 points: RSI < 35 (oversold)
+1 point:  Price > MA20
+1 point:  MA20 > MA50
+1 point:  MACD > Signal Line
+1 point:  Volume > 1.5x average (on up day)
-2 points: RSI > 65 (overbought)
-1 point:  Price < MA20
-1 point:  MA20 < MA50

Signal Output:
Score ≥ +4  → STRONG BUY 🟢
Score +2/+3 → BUY 🟢
Score -1/+1 → HOLD 🟡
Score -2/-3 → SELL 🔴
Score ≤ -4  → STRONG SELL 🔴
```

**Files:**
- `analysis/technical.py` - Technical indicator engine (834 lines)
- `analysis/signals.py` - Signal scoring and aggregation (421 lines)

---

### 3. On-Chain Intelligence
**Status:** ✅ Fully Operational

**Data Sources (All Free APIs):**
- **Whale Movement Tracking**
  - Large transaction detection (>$100K)
  - Exchange inflow/outflow monitoring
  - Wallet concentration analysis
  
- **Network Metrics**
  - Active addresses
  - Transaction volume
  - Hash rate (BTC)
  - Gas prices (ETH)
  
- **Exchange Flow Analysis**
  - Net exchange inflows/outflows
  - Exchange reserve levels
  - Whale exchange deposits (bearish signal)
  
**Alert Thresholds:**
- Whale transaction: > $100,000
- Net exchange inflow: > 1,000 BTC or 10,000 ETH
- Address activity spike: > 50% daily increase

**Files:**
- `data/onchain_data.py` - On-chain data fetching (524 lines)
- `analysis/onchain_signals.py` - Signal generation (289 lines)

---

### 4. Multi-Source Sentiment Analysis
**Status:** ✅ Fully Operational

**Data Sources:**
1. **Reddit Integration** (via PRAW)
   - r/cryptocurrency, r/bitcoin, r/ethereum, r/CryptoMarkets
   - Sentiment scoring: Bullish/Neutral/Bearish
   - Mention volume tracking
   - Top posts and comments analysis

2. **RSS News Aggregation** (9 feeds)
   - CoinDesk, CoinTelegraph, Decrypt, The Block
   - Bitcoin Magazine, Ethereum Foundation, DeFi Pulse
   - Keyword filtering for relevance
   - News clustering by topic

3. **Fear & Greed Index**
   - Alternative.me API integration
   - Historical trend tracking
   - Extreme fear/greed alerts

4. **Twitter/X Scraping** (Optional - Playwright-based)
   - Crypto influencer tracking
   - Token mention monitoring
   - Sentiment from major accounts
   - Redis-based job queue
   - Proxy rotation support

**Sentiment Scoring:**
```
Aggregate Sentiment = 
  (Reddit Score × 0.3) + 
  (News Score × 0.3) + 
  (Fear/Greed × 0.2) + 
  (Twitter Score × 0.2)

Output: -1.0 (max bearish) to +1.0 (max bullish)
```

**Files:**
- `data/sentiment_data.py` - Reddit & RSS integration (612 lines)
- `data/twitter_scraper/` - Twitter integration (6 modules, 2,847 lines)
- `analysis/sentiment_analysis.py` - Sentiment aggregation (478 lines)

---

### 5. AI-Powered Market Analysis
**Status:** ✅ Fully Operational

**AI Engine:** Anthropic Claude 3 Haiku (cost-optimized)

**Analysis Types:**
1. **Market Briefings** (5x daily)
   - Top gainers/losers analysis
   - Macro market commentary
   - Per-coin technical summary
   - News impact assessment
   - Risk/opportunity radar

2. **Opening Reports** (market open)
   - Overnight news summary
   - Session outlook
   - Key levels to watch
   - Risk warnings

3. **Closing Reports** (market close)
   - Daily performance review
   - Portfolio risk assessment
   - Position sizing suggestions
   - Stop-loss recommendations
   - Next-day opportunities

**Signal Memory System:**
- Persistent signal state in `state/signals.json`
- Prevents AI hallucination/inconsistency
- Signal change requires explicit justification
- Tracks signal history per coin
- Timestamp-based signal aging

**Cost Efficiency:**
- Claude Haiku: ~$0.80/1M input tokens, ~$4/1M output tokens
- Average: 7 API calls/day
- **Monthly cost: $5-10**

**Files:**
- `analysis/ai_analysis.py` - Claude integration (723 lines)
- `analysis/signal_memory.py` - Signal state management (234 lines)
- `analysis/report_generator.py` - Report formatting (591 lines)

---

### 6. Telegram Notification System
**Status:** ✅ Fully Operational

**Message Types:**
1. **Scheduled Briefings**
   - 5x daily (6:00, 10:00, 14:00, 18:00, 22:00 UTC)
   - Market data + AI analysis
   - Formatted with emojis and tables
   
2. **Real-Time Alerts**
   - Price movement alerts (±5% threshold)
   - Volume spike alerts (3x average)
   - Whale transaction alerts
   - News breaking alerts
   - Signal changes (BUY/SELL/HOLD)

3. **Risk Reports**
   - Portfolio risk score (daily close)
   - Correlation analysis
   - Stop-loss warnings
   - Position sizing recommendations

**Features:**
- HTML formatting support
- Inline buttons for quick actions
- Rate limiting (20 msg/min)
- Retry mechanism with exponential backoff
- Message queuing for reliability

**Files:**
- `notifications/telegram_bot.py` - Bot implementation (687 lines)
- `notifications/formatters.py` - Message formatting (412 lines)

---

### 7. Intelligent Job Scheduling
**Status:** ✅ Fully Operational

**Scheduler:** APScheduler (AsyncIO-based)

**Scheduled Jobs:**

| Job | Frequency | Description |
|-----|-----------|-------------|
| **Market Monitor** | Every 60s | Fetch OHLCV from exchanges |
| **Alert Monitor** | Every 5 min | Check price/volume anomalies |
| **Briefing** | 5x daily | AI-powered market analysis |
| **Opening Report** | Daily 9:00 | Pre-market summary |
| **Closing Report** | Daily 18:00 | End-of-day review |
| **Sentiment Scan** | Every 30 min | Reddit/RSS/Twitter updates |
| **On-Chain Scan** | Every 15 min | Whale & network monitoring |

**Features:**
- Job persistence across restarts
- Timezone-aware scheduling
- Graceful shutdown handling
- Health monitoring
- Job status tracking

**Files:**
- `schedulers/main_scheduler.py` - Master scheduler (543 lines)
- `schedulers/market_monitor.py` - Market data jobs (321 lines)
- `schedulers/alert_monitor.py` - Alert jobs (267 lines)
- `schedulers/briefing_scheduler.py` - Report jobs (389 lines)

---

### 8. Data Persistence & State Management
**Status:** ✅ Fully Operational

**Database:** SQLite (crypto_bot.db)

**Schema:**
```sql
-- OHLCV candles
CREATE TABLE candles (
    symbol TEXT,
    timestamp INTEGER,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume REAL,
    PRIMARY KEY (symbol, timestamp)
);

-- Signal history
CREATE TABLE signal_history (
    symbol TEXT,
    timestamp INTEGER,
    signal TEXT,
    score REAL,
    rsi REAL,
    macd REAL,
    bb_position REAL,
    volume_ratio REAL,
    PRIMARY KEY (symbol, timestamp)
);

-- Alert state
CREATE TABLE alert_state (
    symbol TEXT,
    alert_type TEXT,
    timestamp INTEGER,
    value REAL,
    PRIMARY KEY (symbol, alert_type)
);

-- On-chain data
CREATE TABLE onchain_data (
    symbol TEXT,
    timestamp INTEGER,
    metric TEXT,
    value REAL,
    PRIMARY KEY (symbol, timestamp, metric)
);
```

**State Files:**
- `state/signals.json` - Current signals (AI memory)
- `state/alert_state.json` - Alert deduplication
- `data/crypto_bot.db` - SQLite database

**Files:**
- `data/database.py` - Database abstraction (567 lines)
- `data/persistence.py` - Data sync manager (423 lines)

---

### 9. Comprehensive Logging System
**Status:** ✅ Fully Operational

**Log Levels:** DEBUG, INFO, WARNING, ERROR, CRITICAL

**Log Files:**
```
logs/
├── bot.log           # Main bot activity
├── scheduler.log     # Job execution
├── telegram.log      # Notification history
├── market_data.log   # Exchange API calls
├── ai_analysis.log   # Claude API interactions
└── errors.log        # All ERROR+ messages
```

**Features:**
- Rotating file handlers (10MB max, 5 backups)
- Console + file output
- JSON-structured logs (optional)
- Performance metrics logging
- Exception tracebacks

**Files:**
- `config/logging_config.py` - Logging setup (198 lines)

---

### 10. Configuration Management
**Status:** ✅ Fully Operational

**Environment Variables (.env):**
```bash
# Exchange API keys (at least 1 required)
BINANCE_API_KEY=...
COINBASE_API_KEY=...
KRAKEN_API_KEY=...

# AI service (required for analysis)
ANTHROPIC_API_KEY=...

# Telegram (required for notifications)
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...

# Reddit (optional but recommended)
REDDIT_CLIENT_ID=...
REDDIT_CLIENT_SECRET=...

# Database
DATABASE_PATH=./data/crypto_bot.db

# Scheduling
BRIEFING_HOURS=6,10,14,18,22
MARKET_UPDATE_INTERVAL=60

# Alerts
PRICE_ALERT_THRESHOLD=5.0
VOLUME_ALERT_MULTIPLIER=3.0

# Twitter scraper (optional)
ENABLE_TWITTER_SCRAPER=false
REDIS_URL=redis://localhost:6379
```

**Files:**
- `config/settings.py` - Configuration loader (412 lines)
- `config/coins.py` - Tracked symbols (87 lines)
- `.env.example` - Template configuration

---

## 🚧 Phase 2 - Autonomous Trading (Planned)

### 1. Trading Engine
**Status:** 🔨 Stubbed (ready for implementation)

**Planned Features:**
- Order execution via exchange APIs
- Market, limit, stop-loss order types
- Position tracking
- Trade history logging
- Slippage control
- Fee calculation

**Files (stubbed):**
- `trading/executor.py` (124 lines - stub)

---

### 2. Strategy Engine
**Status:** 🔨 Stubbed

**Planned Strategies:**
- RSI Mean Reversion
- MACD Trend Following
- Bollinger Band Breakout
- Multi-timeframe analysis
- ML-based prediction
- Sentiment-weighted signals

**Files (stubbed):**
- `trading/strategies/` (empty directory)

---

### 3. Risk Management
**Status:** 🔨 Stubbed

**Planned Features:**
- Position sizing algorithms
  - Fixed percentage
  - Volatility-adjusted (ATR-based)
  - Risk parity
  - Kelly Criterion
- Stop-loss automation
- Take-profit targets
- Maximum drawdown limits
- Portfolio heat management
- Correlation-adjusted sizing

**Files (stubbed):**
- `trading/risk_manager.py` (156 lines - stub)

---

### 4. Backtesting Framework
**Status:** 🔨 Stubbed

**Planned Features:**
- Historical strategy simulation
- Performance metrics (Sharpe, Sortino, max DD)
- Walk-forward optimization
- Monte Carlo analysis
- Slippage simulation
- Multiple timeframe testing

**Files (stubbed):**
- `trading/backtester.py` (89 lines - stub)

---

### 5. Paper Trading
**Status:** 🔨 Stubbed

**Planned Features:**
- Simulated order execution
- Real-time strategy testing
- Virtual portfolio tracking
- Performance reporting
- Strategy comparison
- Zero-risk testing environment

**Files (stubbed):**
- `trading/paper_trading.py` (67 lines - stub)

---

## 📊 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      ENTRY POINTS                           │
│                  scripts/run_bot.py                         │
│         (528 lines - orchestration & health monitoring)      │
└────────────────────────┬────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┐
         │               │               │
         ▼               ▼               ▼
┌─────────────┐  ┌──────────────┐  ┌──────────────┐
│   CONFIG    │  │  DATABASE    │  │  LOGGING     │
│  LAYER      │  │  CONNECTION  │  │  SETUP       │
└─────────────┘  └──────────────┘  └──────────────┘
         │               │               │
         └───────────────┼───────────────┘
                         │
                         ▼
         ┌───────────────────────────────┐
         │     SCHEDULER (APScheduler)    │
         │    schedulers/main_scheduler   │
         └───────────────┬───────────────┘
                         │
         ┌───────────────┼───────────────┐
         │               │               │
         ▼               ▼               ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ MARKET       │  │ ALERT        │  │ BRIEFING     │
│ MONITOR      │  │ MONITOR      │  │ SCHEDULER    │
│ (every 60s)  │  │ (every 5min) │  │ (5x daily)   │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                 │
       ▼                 ▼                 ▼
┌─────────────────────────────────────────────────┐
│              DATA LAYER                         │
│                                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌──────────┐│
│  │ MARKET DATA │  │ ON-CHAIN    │  │SENTIMENT ││
│  │ (CCXT)      │  │ DATA        │  │DATA      ││
│  └─────────────┘  └─────────────┘  └──────────┘│
└─────────────────────────────────────────────────┘
       │                 │                 │
       └─────────────────┼─────────────────┘
                         ▼
┌─────────────────────────────────────────────────┐
│           ANALYSIS LAYER                        │
│                                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌──────────┐│
│  │ TECHNICAL   │  │ ON-CHAIN    │  │SENTIMENT ││
│  │ INDICATORS  │  │ SIGNALS     │  │ANALYSIS  ││
│  └─────────────┘  └─────────────┘  └──────────┘│
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │   SIGNAL AGGREGATION & SCORING           │  │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │   AI ANALYSIS (Claude 3 Haiku)           │  │
│  │   - Signal memory persistence            │  │
│  │   - Natural language generation          │  │
│  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────┐
│        NOTIFICATION LAYER                       │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │   TELEGRAM BOT                           │  │
│  │   - Scheduled briefings                  │  │
│  │   - Real-time alerts                     │  │
│  │   - Formatted reports                    │  │
│  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────┐
│          PERSISTENCE LAYER                      │
│                                                 │
│  ┌──────────────┐  ┌────────────────────────┐  │
│  │ SQLite DB    │  │ JSON State Files       │  │
│  │ - OHLCV      │  │ - signals.json         │  │
│  │ - Signals    │  │ - alert_state.json     │  │
│  │ - On-chain   │  │                        │  │
│  └──────────────┘  └────────────────────────┘  │
└─────────────────────────────────────────────────┘
```

---

## 🔒 Security & Privacy

### Credential Protection
✅ **Implemented:**
- `.env` for sensitive credentials (gitignored)
- `config/api_keys.py.template` (actual file gitignored)
- No hardcoded secrets in codebase
- `.gitignore` configured to exclude all credential files

### Best Practices
- API keys stored in environment variables only
- Database credentials never committed
- Telegram bot tokens protected
- Exchange API keys with read-only permissions (recommended)

---

## 💰 Cost Analysis

### Monthly Operating Costs

| Component | Provider | Cost |
|-----------|----------|------|
| **Exchange APIs** | Binance/Coinbase/Kraken | **$0** (public endpoints) |
| **Reddit API** | Reddit | **$0** (free tier, 60 req/min) |
| **RSS Feeds** | Various | **$0** (public feeds) |
| **On-Chain APIs** | Free providers | **$0** (rate-limited) |
| **Claude API** | Anthropic | **$5-10** (~7 calls/day × $0.001/call) |
| **Telegram Bot** | Telegram | **$0** (unlimited messages) |
| **Server** | Self-hosted | **~$1** (electricity, Ubuntu 24.04) |
| **Twitter Scraper** | Optional | **$0** (Playwright, self-hosted) |
| **PostgreSQL** | Optional (Twitter) | **$0** (self-hosted) |
| **Redis** | Optional (Twitter) | **$0** (self-hosted) |
| **TOTAL** | | **~$6-11/month** |

### Scaling Costs
- 100 tracked symbols: +$5-10/month (more Claude calls)
- Higher update frequency: No additional cost (same API calls)
- Multiple portfolios: Minimal increase (batch processing)

---

## 🧪 Testing

### Test Coverage
**Status:** 🟡 Basic tests implemented

**Current Tests:**
- `tests/test_technical.py` - Technical indicator validation

**To Be Implemented:**
- Exchange connection tests
- Database integration tests
- Signal scoring tests
- AI prompt validation
- Telegram notification tests
- End-to-end integration tests

**Test Command:**
```bash
pytest tests/ -v --cov=. --cov-report=html
```

---

## 📈 Performance Metrics

### System Requirements
- **CPU:** 1 core minimum, 2+ recommended
- **RAM:** 512MB minimum, 1GB+ recommended
- **Storage:** 500MB minimum (grows with historical data)
- **Network:** Stable internet connection (API calls)
- **OS:** Ubuntu 24.04 / Debian 12+ / any modern Linux

### Resource Usage
- **Average CPU:** 2-5% (idle), 15-30% (during updates)
- **Average RAM:** 150-300MB
- **Database Growth:** ~10MB/month (20 symbols)
- **Log Growth:** ~50MB/month (INFO level)

### API Rate Limits
- **Binance:** 1200 req/min (weight-based)
- **Coinbase:** 10 req/sec (public)
- **Kraken:** 15 req/sec (public)
- **Reddit:** 60 req/min
- **Claude:** 5 req/min (free tier)
- **Telegram:** 30 msg/sec

---

## 🔌 Integration Guide

### How to Add New Data Sources

1. **Create a new data fetcher module:**
```bash
# Create module in data/ directory
touch data/new_source.py
```

2. **Implement the fetcher class:**
```python
# data/new_source.py
from config import get_logger

logger = get_logger(__name__)

class NewSourceFetcher:
    def __init__(self, api_key: str):
        self.api_key = api_key
        logger.info("NewSourceFetcher initialized")
    
    def fetch_data(self, symbol: str):
        # Your implementation
        pass
```

3. **Add to scheduler:**
```python
# schedulers/main_scheduler.py
from data.new_source import NewSourceFetcher

def add_new_source_job(self):
    fetcher = NewSourceFetcher(self.bot_config.NEW_SOURCE_API_KEY)
    
    self.scheduler.add_job(
        fetcher.fetch_data,
        'interval',
        minutes=10,
        id='new_source_job',
        max_instances=1,
    )
```

4. **Update configuration:**
```bash
# .env
NEW_SOURCE_API_KEY=your_api_key_here
```

### How to Add New Technical Indicators

1. **Add indicator function to technical.py:**
```python
# analysis/technical.py
def calculate_new_indicator(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    Calculate your new indicator.
    
    Args:
        df: DataFrame with OHLCV data
        period: Lookback period
        
    Returns:
        Series with indicator values
    """
    # Your calculation logic
    pass
```

2. **Integrate into signal scoring:**
```python
# analysis/signals.py
def calculate_signal_score(indicators: dict) -> int:
    score = 0
    
    # Existing indicators
    if indicators['rsi'] < 30:
        score += 2
    
    # Add your new indicator
    if indicators['new_indicator'] > threshold:
        score += 1
    
    return score
```

### How to Add New Trading Strategies (Phase 2)

1. **Create strategy class:**
```bash
mkdir -p trading/strategies
touch trading/strategies/my_strategy.py
```

2. **Implement base strategy interface:**
```python
# trading/strategies/my_strategy.py
from trading.strategies.base import BaseStrategy

class MyStrategy(BaseStrategy):
    def __init__(self, parameters: dict):
        super().__init__(parameters)
        
    def generate_signal(self, market_data: dict) -> str:
        # Your strategy logic
        # Return: 'BUY', 'SELL', or 'HOLD'
        pass
        
    def calculate_position_size(self, account_balance: float, risk_per_trade: float) -> float:
        # Position sizing logic
        pass
```

3. **Register strategy:**
```python
# trading/executor.py
from trading.strategies.my_strategy import MyStrategy

AVAILABLE_STRATEGIES = {
    'rsi_reversion': RSIReversionStrategy,
    'macd_trend': MACDTrendStrategy,
    'my_strategy': MyStrategy,  # Add here
}
```

---

## 🚀 Deployment Guide

### Quick Start
```bash
# 1. Clone repository
git clone <repository-url>
cd blockChainBot

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 5. Initialize database
python scripts/run_bot.py --init-db

# 6. Backfill historical data (optional)
python scripts/run_bot.py --backfill-days 30

# 7. Run the bot
python scripts/run_bot.py
```

### Production Deployment (systemd)
```bash
# Create systemd service
sudo nano /etc/systemd/system/cryptobot.service
```

```ini
[Unit]
Description=Cryptocurrency Trading Bot
After=network.target

[Service]
Type=simple
User=your_user
WorkingDirectory=/path/to/blockChainBot
Environment="PATH=/path/to/blockChainBot/venv/bin"
ExecStart=/path/to/blockChainBot/venv/bin/python scripts/run_bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable cryptobot
sudo systemctl start cryptobot

# Check status
sudo systemctl status cryptobot

# View logs
sudo journalctl -u cryptobot -f
```

### Docker Deployment (Alternative)
```bash
# Build Docker image
docker build -t crypto-bot .

# Run container
docker run -d \
  --name crypto-bot \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  crypto-bot
```

---

## 🛠️ Development Workflow

### File Integrity Check
```bash
# Compile all Python files to check syntax
find . -name "*.py" -type f | xargs python3 -m py_compile

# Run linter
flake8 . --max-line-length=120 --ignore=E501,W503

# Run tests
pytest tests/ -v
```

### Code Statistics
```bash
# Total lines of Python code
find . -name "*.py" -type f -exec wc -l {} + | tail -1
# Output: 17,303 total

# Module breakdown
wc -l analysis/*.py      # 3,780 lines
wc -l data/*.py          # 3,421 lines
wc -l notifications/*.py # 1,099 lines
wc -l schedulers/*.py    # 1,520 lines
wc -l trading/*.py       # 436 lines (stubs)
wc -l config/*.py        # 697 lines
wc -l scripts/*.py       # 856 lines
wc -l tests/*.py         # 234 lines
```

---

## 📝 Disclaimer

**⚠️ IMPORTANT NOTICE:**

This system is for **informational and educational purposes only**. It does not constitute financial advice, investment advice, trading advice, or any other sort of advice.

**Key Points:**
- Cryptocurrency trading carries substantial risk of loss
- Past performance does not guarantee future results
- Signals and analysis are automated and may contain errors
- Always do your own research (DYOR) before trading
- Never invest more than you can afford to lose
- This bot does not execute trades automatically (Phase 1)
- Future trading features (Phase 2) will require explicit user opt-in

**No Warranty:**
This software is provided "as is", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose, and non-infringement.

**License:**
Private use only. Commercial use prohibited without permission.

---

## 🤝 Contributing

This is currently a private project. Phase 2 (trading engine) contributions will be welcomed once the base implementation is complete.

**Future Contribution Areas:**
- Additional technical indicators
- New data source integrations
- Trading strategy implementations
- Backtesting improvements
- Documentation enhancements
- Bug reports and fixes

---

## 📞 Support

For questions, issues, or feature requests, contact the repository owner.

**Logs Location:** `logs/`  
**Configuration:** `.env` and `config/`  
**Database:** `data/crypto_bot.db`  
**State Files:** `state/`

---

**Built with ❤️ using Python 3.12, Claude AI, and open-source libraries**
