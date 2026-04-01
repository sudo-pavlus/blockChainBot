# BIST Automated Trading Signal Bot — Technical Documentation

## Overview

This system is a fully automated stock market analysis and notification pipeline built for the Istanbul Stock Exchange (BIST). It runs on a Ubuntu 24.04 server, requires no manual intervention during market hours, and delivers structured financial intelligence directly to a Telegram account multiple times per day.

The bot does not make trades. It analyzes real market data, computes technical indicators, aggregates financial news, and uses a large language model to produce natural language commentary — all delivered as formatted Telegram messages.

---

## System Components

### 1. `bist_fiyat.py` — Market Data Engine

This is the core data layer. Every other script imports from this module.

**What it does:**

It connects to Yahoo Finance via the `yfinance` library and fetches two categories of data:

- **General market data** for 20 major BIST stocks (THYAO, GARAN, AKBNK, TUPRS, EREGL, KCHOL, SISE, BIMAS, YKBNK, TOASO, FROTO, PGSUS, EKGYO, TTKOM, SAHOL, VESTL, ARCLK, TCELL, ASELS, XU100). For each, it retrieves the current price and daily percentage change.

- **Deep portfolio data** for 5 personally held stocks (FENER, AKBNK, TTRAK, ASELS, AKSEN). For each, it retrieves current price, daily change, 52-week high/low, P/E ratio, analyst consensus target price, and market capitalization.

**Technical indicators computed from scratch using numpy (no TA-Lib dependency):**

- **RSI (Relative Strength Index, 14-period)** — Uses Wilder smoothing to calculate momentum. Values below 30 flag oversold conditions (potential buying opportunity), values above 70 flag overbought conditions (potential selling pressure).

- **MACD (Moving Average Convergence Divergence, 12/26/9)** — Computes two exponential moving averages (EMA12 and EMA26), subtracts them to get the MACD line, then applies a 9-period EMA to get the signal line. When MACD crosses above the signal line it indicates bullish momentum; below indicates bearish.

- **Bollinger Bands (20-period, 2 standard deviations)** — Plots upper, middle, and lower bands around a 20-day moving average. Price touching the lower band may indicate oversold; touching the upper band may indicate overbought.

- **MA20 and MA50 (Simple Moving Averages)** — 20-day and 50-day averages of closing prices. When price is above MA20 which is above MA50, the stock is in an uptrend. The reverse indicates a downtrend.

- **Support and Resistance** — Calculated as the minimum low and maximum high of the last 20 trading days. These are real price levels where the stock has historically reversed.

- **Volume Ratio** — Compares today's volume to the 20-day average volume. A ratio above 1.5x on an up day signals strong conviction behind the move.

**Composite signal scoring:**

Each stock receives a numerical score based on all indicators combined:
- RSI below 35 → +2 points
- RSI above 65 → -2 points
- Price above MA20 → +1 point
- MA20 above MA50 → +1 point
- Price below MA20 → -1 point
- MA20 below MA50 → -1 point
- MACD above signal line → +1 point
- Volume above 1.5x average on an up day → +1 point

Score ≥ 3 generates a BUY signal. Score ≤ -3 generates a SELL signal. Everything else is HOLD.

The module exposes a `tum_veri()` function that returns all market and portfolio data as a structured Python dictionary, allowing other scripts to import it directly instead of spawning subprocesses.

---

### 2. `telegram_briefing.py` — Bi-Hourly Briefing

Runs 5 times per day at 10:00, 12:00, 14:00, 16:00, and 18:00 on weekdays.

**What it does:**

1. Imports live market data from `bist_fiyat.py`
2. Identifies the top 5 gainers and top 5 losers from the general market
3. Fetches and filters news from 9 RSS feeds
4. Loads the previous signal memory from `.signals.json`
5. Constructs a structured prompt containing all real data
6. Sends the prompt to Claude Haiku API
7. Receives and forwards the AI analysis to Telegram
8. Saves the new signals back to `.signals.json`

**Two Telegram messages are sent per run:**

- **Message 1** — Raw market data: BIST 100 index, top gainers, top losers, portfolio prices with analyst targets and upside percentages. No AI involved, just real numbers.

- **Message 2** — AI analysis: News summary, macro commentary, per-stock technical analysis with signal and reasoning, and an Opportunity Radar for stocks outside the portfolio that show potential based on news or momentum.

---

### 3. `opening_report.py` — Morning Report

Runs once per day at 10:05 on weekdays, five minutes after the market opens.

**What it does:**

Fetches overnight and morning news from RSS feeds, loads portfolio data, retrieves previous signals, and sends a concise opening brief to Telegram covering:

- Overnight news and their expected market impact
- Session outlook for the day
- Per-stock opening note with signal and rationale
- Key risk or opportunity to watch during the session

This report focuses on what happened while the market was closed and what to expect at the open.

---

### 4. `closing_report.py` — End of Day Report

Runs once per day at 18:10 on weekdays, ten minutes after the market closes.

**What it does:**

In addition to the standard news fetch and AI analysis, this script performs a quantitative portfolio risk assessment:

**Risk scoring:**
Each stock is scored based on three factors:
- Volatility risk — the 52-week price range as a percentage of the 52-week low
- Daily movement risk — how large today's price move was relative to a 5% threshold
- Position risk — how close the current price is to the 52-week low (lower = higher risk)

These three scores are weighted (30% volatility, 40% daily move, 30% position) to produce a per-stock risk score between 0 and 1.

**Correlation analysis:**
Counts how many portfolio stocks moved in the same direction today. High correlation (most stocks moving together) amplifies the overall portfolio risk score, since diversification is providing less protection.

**Portfolio risk level:**
- Score above 0.65 → HIGH RISK (🔴)
- Score 0.35–0.65 → MEDIUM RISK (🟡)
- Score below 0.35 → LOW RISK (🟢)

**Position sizing suggestions:**
Uses a risk parity approach — stocks with lower risk scores receive higher recommended weights. Calculated as the inverse of each stock's risk score, normalized to sum to 100%.

**Stop-loss alerts:**
Flags any stock that is within 5% of its 52-week low, or that has fallen more than 5% in a single day, as a stop-loss review candidate.

Three Telegram messages are sent: the risk report, then the AI analysis, then the next-day opportunity radar.

---

### 5. `alert_monitor.py` — Real-Time Anomaly Detection

Runs every 15 minutes from 10:00 to 18:00 on weekdays.

**What it does:**

Checks for sudden abnormal movements without using any paid API calls:

- Fetches current prices for all portfolio stocks and the BIST 100 index
- Compares to previous close
- Triggers an immediate Telegram alert if any portfolio stock moves more than ±5% intraday
- Triggers an alert if BIST 100 moves more than ±3% intraday
- Scans the latest RSS news for breaking keywords: bankruptcy, concordat, operation, arrest, shutdown, attack, earthquake, crisis, flash, breaking news

A state file (`.alert_state.json`) tracks which alerts have already been sent in the current session, preventing duplicate notifications for the same event.

This component runs entirely free — no Claude API calls are made.

---

### 6. Signal Memory System — `.signals.json`

All three reporting scripts (briefing, opening, closing) share a single JSON file that stores the most recent buy/sell/hold signal for each stock along with the timestamp it was issued.

Before each analysis, the previous signals are loaded and injected into the Claude prompt. The model is explicitly instructed that changing a signal requires a concrete justification based on news or data — a rule enforced entirely through prompt engineering.

This prevents the common failure mode where an LLM generates inconsistent recommendations across separate sessions because it has no memory of what it previously said.

Example state:
```json
{
  "FENER": { "sinyal": "TUT", "tarih": "11.03.2026 10:05" },
  "AKBNK": { "sinyal": "TUT", "tarih": "11.03.2026 10:05" },
  "TTRAK": { "sinyal": "İZLE", "tarih": "11.03.2026 12:00" },
  "ASELS": { "sinyal": "AL",  "tarih": "11.03.2026 14:00" },
  "AKSEN": { "sinyal": "TUT", "tarih": "11.03.2026 10:05" }
}
```

---

## News Aggregation

All scripts pull from the same 9 RSS feeds:

| Source | Type |
|--------|------|
| BBC Turkish | General news |
| Bloomberg HT | Financial news |
| KAP (Public Disclosure Platform) | Official company filings |
| Haberturk Economy | Economy news |
| Sabah Economy | Economy news |
| NTV Economy | Economy news |
| Ekonomim | Financial news |
| Borsa Gundem | Stock market news |
| Dunya | Business news |

News is filtered by a keyword list covering stock tickers, macroeconomic terms, and sector keywords. The filtered headlines and summaries are passed directly into the Claude prompt as context.

---

## Automation

All scripts run on a Linux cron schedule on a Ubuntu 24.04 server:

```
# Bi-hourly briefing
0 10,12,14,16,18 * * 1-5   python3 telegram_briefing.py

# Opening report
5 10 * * 1-5                python3 opening_report.py

# Closing report
10 18 * * 1-5               python3 closing_report.py

# Alert monitor (every 15 minutes during market hours)
*/15 10-18 * * 1-5          python3 alert_monitor.py
```

---

## Cost Analysis

| Component | Monthly Cost |
|-----------|-------------|
| yfinance market data | $0 |
| RSS news feeds | $0 |
| Alert monitor (no API) | $0 |
| Claude Haiku API (~7 calls/day) | ~$1.50–2.50 |
| Server electricity | negligible |
| **Total** | **~$1.50–2.50/month** |

Claude Haiku was chosen specifically for its low cost ($0.80/1M input tokens, $4.00/1M output tokens) while maintaining sufficient quality for financial commentary tasks.

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────┐
│                     Every 15 minutes                     │
│                    alert_monitor.py                      │
│         yfinance prices + RSS keywords → Telegram        │
│                    (no API calls, free)                  │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│              5x daily / once at open / once at close     │
│                                                          │
│  yfinance ──────────────────────────────────┐           │
│  (prices, technicals, fundamentals)         │           │
│                                             ▼           │
│  RSS Feeds ──► keyword filter ──► structured context    │
│  (9 sources)                                │           │
│                                             ▼           │
│  .signals.json ──► previous signals ──► Claude Haiku    │
│                                             │           │
│                                             ▼           │
│                                      Telegram Bot       │
│                                             │           │
│                                             ▼           │
│                                    .signals.json        │
│                                      (updated)          │
└─────────────────────────────────────────────────────────┘
```

---

## Technology Stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.12 |
| Market data | yfinance |
| Technical indicators | numpy (custom implementation) |
| News | feedparser + 9 RSS feeds |
| AI analysis | Anthropic Claude Haiku API |
| Notifications | Telegram Bot API |
| Scheduling | Linux cron |
| State persistence | JSON |
| Server | Ubuntu 24.04 |

---

## Limitations

- Technical indicator signals are based on 3 months of historical data from Yahoo Finance. Thin or illiquid stocks may produce unreliable signals.
- The AI commentary is only as good as the news available in the RSS feeds at the time of the run. Events not covered by these sources will not be reflected.
- This system does not execute trades. All signals are informational only.
- Nothing in this system constitutes financial advice.
