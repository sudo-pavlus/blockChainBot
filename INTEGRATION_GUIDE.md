# Integration Guide - Adding New Patches & Extensions

This guide explains how to integrate new data sources, indicators, strategies, and features into the Cryptocurrency Trading Bot while maintaining code quality and system integrity.

---

## 📋 Table of Contents

1. [Adding New Data Sources](#adding-new-data-sources)
2. [Adding Technical Indicators](#adding-technical-indicators)
3. [Adding Trading Strategies (Phase 2)](#adding-trading-strategies-phase-2)
4. [Adding Notification Channels](#adding-notification-channels)
5. [Extending the AI Analysis](#extending-the-ai-analysis)
6. [Adding Scheduled Jobs](#adding-scheduled-jobs)
7. [Database Schema Changes](#database-schema-changes)
8. [Testing Your Patch](#testing-your-patch)
9. [Code Quality Standards](#code-quality-standards)
10. [Patch Submission Checklist](#patch-submission-checklist)

---

## 1. Adding New Data Sources

### Step 1: Create the Data Fetcher Module

Create a new Python module in the `data/` directory:

```bash
touch data/my_data_source.py
```

### Step 2: Implement the Fetcher Class

```python
# data/my_data_source.py
"""
My Data Source Fetcher

Fetches data from [Source Name] API.
Documentation: https://...
Rate Limit: X requests per minute
"""

import requests
from typing import Dict, List, Optional
from config import get_logger

logger = get_logger(__name__)


class MyDataSourceFetcher:
    """Fetches data from [Source Name]."""
    
    BASE_URL = "https://api.example.com"
    
    def __init__(self, api_key: str):
        """
        Initialize the fetcher.
        
        Args:
            api_key: API key for authentication
        """
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "CryptoBot/1.0"
        })
        logger.info("MyDataSourceFetcher initialized")
    
    def fetch_data(self, symbol: str) -> Optional[Dict]:
        """
        Fetch data for a specific symbol.
        
        Args:
            symbol: Trading symbol (e.g., 'BTC/USD')
            
        Returns:
            Dict with data or None on error
        """
        try:
            endpoint = f"{self.BASE_URL}/v1/data/{symbol}"
            response = self.session.get(endpoint, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            logger.debug(f"Fetched data for {symbol}: {data}")
            return data
            
        except requests.RequestException as e:
            logger.error(f"Failed to fetch data for {symbol}: {e}")
            return None
    
    def fetch_batch(self, symbols: List[str]) -> Dict[str, Dict]:
        """
        Fetch data for multiple symbols.
        
        Args:
            symbols: List of trading symbols
            
        Returns:
            Dict mapping symbols to their data
        """
        results = {}
        for symbol in symbols:
            data = self.fetch_data(symbol)
            if data:
                results[symbol] = data
        return results
```

### Step 3: Add Configuration

Update `.env.example` and `.env`:

```bash
# My Data Source
MY_DATA_SOURCE_API_KEY=your_api_key_here
MY_DATA_SOURCE_ENABLED=true
```

Update `config/settings.py`:

```python
class BotConfig:
    # ... existing config ...
    
    # My Data Source
    MY_DATA_SOURCE_API_KEY: str = os.getenv("MY_DATA_SOURCE_API_KEY", "")
    MY_DATA_SOURCE_ENABLED: bool = os.getenv("MY_DATA_SOURCE_ENABLED", "false").lower() == "true"
```

### Step 4: Integrate with Scheduler

Update `schedulers/main_scheduler.py`:

```python
from data.my_data_source import MyDataSourceFetcher

class BotScheduler:
    def __init__(self, ...):
        # ... existing init ...
        
        # Initialize my data source
        if self.bot_config.MY_DATA_SOURCE_ENABLED:
            self.my_data_fetcher = MyDataSourceFetcher(
                self.bot_config.MY_DATA_SOURCE_API_KEY
            )
            self._schedule_my_data_jobs()
    
    def _schedule_my_data_jobs(self):
        """Schedule jobs for my data source."""
        self.scheduler.add_job(
            self._fetch_my_data,
            'interval',
            minutes=15,  # Adjust frequency
            id='my_data_source_job',
            max_instances=1,
            replace_existing=True,
        )
        logger.info("My data source jobs scheduled")
    
    def _fetch_my_data(self):
        """Fetch data from my data source."""
        try:
            symbols = get_non_stablecoin_symbols()
            data = self.my_data_fetcher.fetch_batch(symbols)
            
            # Process and store data
            for symbol, values in data.items():
                self._store_my_data(symbol, values)
                
            logger.info(f"Fetched data for {len(data)} symbols")
            
        except Exception as e:
            logger.error(f"My data fetch failed: {e}")
    
    def _store_my_data(self, symbol: str, data: dict):
        """Store data in database."""
        # Implement storage logic
        pass
```

### Step 5: Add Database Storage (if needed)

Update `data/database.py`:

```python
class Database:
    def store_my_data(self, symbol: str, data: dict):
        """Store custom data in database."""
        query = """
            INSERT OR REPLACE INTO my_data_table
            (symbol, timestamp, value1, value2)
            VALUES (?, ?, ?, ?)
        """
        self.execute(query, (
            symbol,
            int(time.time()),
            data.get('value1'),
            data.get('value2'),
        ))
```

### Step 6: Create Database Migration

Create `scripts/migrations/001_add_my_data_table.sql`:

```sql
-- Migration: Add my_data_table
-- Date: 2026-04-01
-- Description: Stores data from My Data Source

CREATE TABLE IF NOT EXISTS my_data_table (
    symbol TEXT NOT NULL,
    timestamp INTEGER NOT NULL,
    value1 REAL,
    value2 REAL,
    PRIMARY KEY (symbol, timestamp)
);

CREATE INDEX IF NOT EXISTS idx_my_data_symbol 
ON my_data_table(symbol);

CREATE INDEX IF NOT EXISTS idx_my_data_timestamp 
ON my_data_table(timestamp);
```

---

## 2. Adding Technical Indicators

### Step 1: Implement Indicator Function

Add to `analysis/technical.py`:

```python
def calculate_awesome_oscillator(df: pd.DataFrame, 
                                 short_period: int = 5, 
                                 long_period: int = 34) -> pd.Series:
    """
    Calculate Awesome Oscillator.
    
    AO = SMA(median_price, 5) - SMA(median_price, 34)
    
    Args:
        df: DataFrame with OHLC data
        short_period: Short moving average period
        long_period: Long moving average period
        
    Returns:
        Series with AO values
    """
    median_price = (df['high'] + df['low']) / 2
    
    short_sma = median_price.rolling(window=short_period).mean()
    long_sma = median_price.rolling(window=long_period).mean()
    
    ao = short_sma - long_sma
    return ao


def calculate_vwap(df: pd.DataFrame) -> pd.Series:
    """
    Calculate Volume Weighted Average Price.
    
    VWAP = Σ(Price × Volume) / Σ(Volume)
    
    Args:
        df: DataFrame with OHLCV data
        
    Returns:
        Series with VWAP values
    """
    typical_price = (df['high'] + df['low'] + df['close']) / 3
    vwap = (typical_price * df['volume']).cumsum() / df['volume'].cumsum()
    return vwap
```

### Step 2: Add to Indicator Calculator

Update `analysis/technical.py`:

```python
class TechnicalAnalyzer:
    def calculate_all_indicators(self, df: pd.DataFrame) -> dict:
        """Calculate all technical indicators."""
        indicators = {
            'rsi': calculate_rsi(df),
            'macd': calculate_macd(df),
            'bb_upper': calculate_bollinger_bands(df)[0],
            'bb_lower': calculate_bollinger_bands(df)[1],
            
            # Add your new indicators
            'awesome_oscillator': calculate_awesome_oscillator(df),
            'vwap': calculate_vwap(df),
        }
        return indicators
```

### Step 3: Integrate into Signal Scoring

Update `analysis/signals.py`:

```python
def calculate_composite_score(indicators: dict, 
                              current_price: float) -> dict:
    """
    Calculate composite signal score.
    
    Returns:
        Dict with score, signal, and breakdown
    """
    score = 0
    breakdown = {}
    
    # Existing indicators
    if indicators['rsi'] < 30:
        score += 2
        breakdown['rsi'] = 'oversold (+2)'
    
    # Add your new indicator logic
    if indicators['awesome_oscillator'] > 0:
        score += 1
        breakdown['ao'] = 'bullish (+1)'
    elif indicators['awesome_oscillator'] < 0:
        score -= 1
        breakdown['ao'] = 'bearish (-1)'
    
    if current_price > indicators['vwap']:
        score += 1
        breakdown['vwap'] = 'above VWAP (+1)'
    
    # Determine signal
    if score >= 4:
        signal = 'STRONG_BUY'
    elif score >= 2:
        signal = 'BUY'
    elif score <= -4:
        signal = 'STRONG_SELL'
    elif score <= -2:
        signal = 'SELL'
    else:
        signal = 'HOLD'
    
    return {
        'score': score,
        'signal': signal,
        'breakdown': breakdown,
    }
```

### Step 4: Add Unit Tests

Create `tests/test_my_indicator.py`:

```python
import pytest
import pandas as pd
import numpy as np
from analysis.technical import calculate_awesome_oscillator, calculate_vwap


def test_awesome_oscillator():
    """Test Awesome Oscillator calculation."""
    # Create test data
    df = pd.DataFrame({
        'high': [10, 11, 12, 13, 14],
        'low': [9, 10, 11, 12, 13],
        'close': [9.5, 10.5, 11.5, 12.5, 13.5],
    })
    
    ao = calculate_awesome_oscillator(df)
    
    # Verify output
    assert isinstance(ao, pd.Series)
    assert len(ao) == len(df)
    assert not ao.isna().all()  # Should have some non-NaN values


def test_vwap():
    """Test VWAP calculation."""
    df = pd.DataFrame({
        'high': [10, 11, 12],
        'low': [9, 10, 11],
        'close': [9.5, 10.5, 11.5],
        'volume': [1000, 1500, 2000],
    })
    
    vwap = calculate_vwap(df)
    
    assert isinstance(vwap, pd.Series)
    assert len(vwap) == len(df)
    assert (vwap >= df['low']).all()
    assert (vwap <= df['high']).all()
```

---

## 3. Adding Trading Strategies (Phase 2)

### Step 1: Create Base Strategy Interface

`trading/strategies/base.py`:

```python
from abc import ABC, abstractmethod
from typing import Dict, Tuple

class BaseStrategy(ABC):
    """Base class for all trading strategies."""
    
    def __init__(self, parameters: dict):
        """
        Initialize strategy with parameters.
        
        Args:
            parameters: Strategy-specific parameters
        """
        self.parameters = parameters
        self.name = self.__class__.__name__
    
    @abstractmethod
    def generate_signal(self, market_data: dict) -> Tuple[str, float]:
        """
        Generate trading signal based on market data.
        
        Args:
            market_data: Dict containing price, volume, indicators
            
        Returns:
            Tuple of (signal, confidence) where:
            - signal: 'BUY', 'SELL', or 'HOLD'
            - confidence: 0.0 to 1.0
        """
        pass
    
    @abstractmethod
    def calculate_position_size(self, 
                               account_balance: float, 
                               current_price: float,
                               volatility: float) -> float:
        """
        Calculate position size for this trade.
        
        Args:
            account_balance: Total account balance
            current_price: Current asset price
            volatility: ATR or similar volatility measure
            
        Returns:
            Position size in quote currency
        """
        pass
    
    def validate_signal(self, signal: str, market_data: dict) -> bool:
        """
        Validate signal against market conditions.
        
        Args:
            signal: Trading signal
            market_data: Current market data
            
        Returns:
            True if signal is valid, False otherwise
        """
        # Default implementation
        return True
```

### Step 2: Implement Your Strategy

`trading/strategies/my_strategy.py`:

```python
from typing import Tuple, Dict
from .base import BaseStrategy

class MyAwesomeStrategy(BaseStrategy):
    """
    My Awesome Trading Strategy.
    
    Strategy Logic:
    - Enter long when RSI < 30 and MACD crosses above signal
    - Exit when RSI > 70 or stop-loss hit
    - Position size based on ATR
    """
    
    def __init__(self, parameters: dict = None):
        default_params = {
            'rsi_oversold': 30,
            'rsi_overbought': 70,
            'macd_signal_threshold': 0,
            'stop_loss_atr_multiplier': 2.0,
            'risk_per_trade': 0.02,  # 2% risk per trade
        }
        
        if parameters:
            default_params.update(parameters)
        
        super().__init__(default_params)
    
    def generate_signal(self, market_data: dict) -> Tuple[str, float]:
        """
        Generate trading signal.
        
        Args:
            market_data: {
                'price': float,
                'rsi': float,
                'macd': float,
                'macd_signal': float,
                'atr': float,
                ...
            }
            
        Returns:
            (signal, confidence)
        """
        rsi = market_data.get('rsi')
        macd = market_data.get('macd')
        macd_signal = market_data.get('macd_signal')
        
        # Buy conditions
        if (rsi < self.parameters['rsi_oversold'] and 
            macd > macd_signal):
            confidence = (30 - rsi) / 30  # 0.0 to 1.0
            return ('BUY', confidence)
        
        # Sell conditions
        if rsi > self.parameters['rsi_overbought']:
            confidence = (rsi - 70) / 30
            return ('SELL', confidence)
        
        # Hold
        return ('HOLD', 0.5)
    
    def calculate_position_size(self, 
                               account_balance: float,
                               current_price: float,
                               volatility: float) -> float:
        """
        Calculate position size using ATR-based risk management.
        
        Position Size = (Account Balance × Risk%) / (ATR × Multiplier)
        """
        risk_amount = account_balance * self.parameters['risk_per_trade']
        stop_loss_distance = volatility * self.parameters['stop_loss_atr_multiplier']
        
        if stop_loss_distance == 0:
            return 0
        
        position_size = risk_amount / stop_loss_distance
        
        # Limit position size to 20% of account
        max_position = account_balance * 0.2
        return min(position_size, max_position)
    
    def validate_signal(self, signal: str, market_data: dict) -> bool:
        """Validate signal against market conditions."""
        # Don't trade during low liquidity
        if market_data.get('volume', 0) < market_data.get('avg_volume', 1) * 0.5:
            return False
        
        # Don't trade if spread is too wide
        if market_data.get('spread', 0) > current_price * 0.01:  # >1% spread
            return False
        
        return True
```

### Step 3: Register Strategy

Update `trading/executor.py`:

```python
from trading.strategies.my_strategy import MyAwesomeStrategy

AVAILABLE_STRATEGIES = {
    'rsi_mean_reversion': RSIMeanReversionStrategy,
    'macd_trend': MACDTrendStrategy,
    'my_awesome_strategy': MyAwesomeStrategy,  # Add here
}


def get_strategy(strategy_name: str, parameters: dict = None):
    """
    Get strategy instance by name.
    
    Args:
        strategy_name: Name of the strategy
        parameters: Strategy parameters
        
    Returns:
        Strategy instance
        
    Raises:
        ValueError: If strategy not found
    """
    if strategy_name not in AVAILABLE_STRATEGIES:
        raise ValueError(f"Unknown strategy: {strategy_name}")
    
    return AVAILABLE_STRATEGIES[strategy_name](parameters)
```

### Step 4: Add Strategy Tests

`tests/test_my_strategy.py`:

```python
import pytest
from trading.strategies.my_strategy import MyAwesomeStrategy


def test_strategy_buy_signal():
    """Test buy signal generation."""
    strategy = MyAwesomeStrategy()
    
    market_data = {
        'price': 100.0,
        'rsi': 25,  # Oversold
        'macd': 0.5,
        'macd_signal': 0.3,  # MACD > signal
        'atr': 2.0,
        'volume': 1000,
        'avg_volume': 1000,
    }
    
    signal, confidence = strategy.generate_signal(market_data)
    
    assert signal == 'BUY'
    assert 0 < confidence <= 1.0


def test_strategy_position_size():
    """Test position size calculation."""
    strategy = MyAwesomeStrategy({'risk_per_trade': 0.02})
    
    position_size = strategy.calculate_position_size(
        account_balance=10000,
        current_price=100,
        volatility=2.0,  # ATR
    )
    
    # With 2% risk and ATR=2, position should be around 50 units
    assert 0 < position_size < 2000  # Max 20% of account
```

---

## 4. Adding Notification Channels

### Step 1: Create Notification Handler

`notifications/discord_bot.py`:

```python
"""
Discord notification handler.
"""

import discord
from discord.ext import commands
from typing import Optional
from config import get_logger

logger = get_logger(__name__)


class DiscordBot:
    """Discord bot for notifications."""
    
    def __init__(self, token: str, channel_id: int):
        """
        Initialize Discord bot.
        
        Args:
            token: Discord bot token
            channel_id: Channel ID for notifications
        """
        self.token = token
        self.channel_id = channel_id
        
        intents = discord.Intents.default()
        self.bot = commands.Bot(command_prefix='!', intents=intents)
        
        self.channel: Optional[discord.TextChannel] = None
        
        logger.info("DiscordBot initialized")
    
    async def start(self):
        """Start the bot."""
        await self.bot.start(self.token)
        self.channel = self.bot.get_channel(self.channel_id)
        logger.info(f"DiscordBot connected to channel {self.channel_id}")
    
    async def send_message(self, message: str):
        """
        Send a message to the configured channel.
        
        Args:
            message: Message to send
        """
        if not self.channel:
            logger.error("Channel not initialized")
            return
        
        try:
            await self.channel.send(message)
            logger.debug(f"Sent message: {message[:50]}...")
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
    
    async def send_embed(self, title: str, description: str, 
                        color: int = 0x00ff00):
        """
        Send an embed message.
        
        Args:
            title: Embed title
            description: Embed description
            color: Embed color (hex)
        """
        embed = discord.Embed(
            title=title,
            description=description,
            color=color,
        )
        
        try:
            await self.channel.send(embed=embed)
        except Exception as e:
            logger.error(f"Failed to send embed: {e}")
```

### Step 2: Integrate with Notification System

Update `notifications/__init__.py`:

```python
from .telegram_bot import TelegramBot
from .discord_bot import DiscordBot

__all__ = ['TelegramBot', 'DiscordBot']
```

Update `scripts/run_bot.py`:

```python
def start_notification_bots():
    """Initialize all notification bots."""
    bots = {}
    
    # Telegram
    if bot_config.TELEGRAM_BOT_TOKEN:
        bots['telegram'] = TelegramBot(bot_config)
        logger.info("Telegram bot initialized")
    
    # Discord
    if bot_config.DISCORD_BOT_TOKEN:
        bots['discord'] = DiscordBot(
            bot_config.DISCORD_BOT_TOKEN,
            bot_config.DISCORD_CHANNEL_ID,
        )
        logger.info("Discord bot initialized")
    
    return bots
```

---

## 5. Extending the AI Analysis

### Step 1: Add Custom Analysis Module

`analysis/custom_analysis.py`:

```python
"""
Custom AI analysis module.
"""

from typing import Dict
from config import get_logger

logger = get_logger(__name__)


class CustomAnalyzer:
    """Custom analysis using AI."""
    
    def __init__(self, ai_client):
        """
        Initialize analyzer.
        
        Args:
            ai_client: Anthropic Claude client
        """
        self.ai_client = ai_client
    
    def analyze_market_regime(self, market_data: dict) -> str:
        """
        Analyze current market regime.
        
        Args:
            market_data: Market indicators and prices
            
        Returns:
            Market regime: 'BULL', 'BEAR', 'SIDEWAYS', 'VOLATILE'
        """
        prompt = f"""
        Analyze the current market regime based on:
        
        - RSI: {market_data['rsi']}
        - MACD: {market_data['macd']}
        - Volatility (ATR): {market_data['atr']}
        - Volume ratio: {market_data['volume_ratio']}
        - Price trend (MA20): {market_data['ma20_trend']}
        
        Classify the market as one of:
        - BULL: Strong uptrend
        - BEAR: Strong downtrend
        - SIDEWAYS: Range-bound
        - VOLATILE: High volatility, no clear trend
        
        Respond with ONLY one word.
        """
        
        response = self.ai_client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=10,
            messages=[{"role": "user", "content": prompt}],
        )
        
        regime = response.content[0].text.strip().upper()
        logger.info(f"Market regime: {regime}")
        return regime
```

### Step 2: Integrate into Report Generator

Update `analysis/report_generator.py`:

```python
from analysis.custom_analysis import CustomAnalyzer

class ReportGenerator:
    def __init__(self, ...):
        # ... existing init ...
        self.custom_analyzer = CustomAnalyzer(self.ai_client)
    
    def generate_briefing(self, market_data: dict) -> str:
        """Generate market briefing."""
        # ... existing briefing logic ...
        
        # Add custom analysis
        regime = self.custom_analyzer.analyze_market_regime(market_data)
        
        report += f"\n\n📊 **Market Regime:** {regime}\n"
        
        return report
```

---

## 6. Adding Scheduled Jobs

### Step 1: Create Job Function

Add to `schedulers/custom_jobs.py`:

```python
"""
Custom scheduled jobs.
"""

from config import get_logger

logger = get_logger(__name__)


def my_custom_job(database, telegram_bot):
    """
    My custom scheduled job.
    
    Args:
        database: Database instance
        telegram_bot: Telegram bot instance
    """
    try:
        logger.info("Running my custom job...")
        
        # Your job logic here
        data = fetch_custom_data()
        result = process_data(data)
        
        # Send notification
        if telegram_bot:
            telegram_bot.send_message(f"Custom job result: {result}")
        
        logger.info("Custom job completed successfully")
        
    except Exception as e:
        logger.error(f"Custom job failed: {e}")
```

### Step 2: Schedule the Job

Update `schedulers/main_scheduler.py`:

```python
from schedulers.custom_jobs import my_custom_job

class BotScheduler:
    def _schedule_all_jobs(self):
        """Schedule all bot jobs."""
        self._schedule_market_jobs()
        self._schedule_alert_jobs()
        self._schedule_briefing_jobs()
        self._schedule_custom_jobs()  # Add this
    
    def _schedule_custom_jobs(self):
        """Schedule custom jobs."""
        # Run every hour
        self.scheduler.add_job(
            my_custom_job,
            'interval',
            hours=1,
            args=[self.database, self.telegram_bot],
            id='my_custom_job',
            max_instances=1,
            replace_existing=True,
        )
        
        # Run at specific time daily
        self.scheduler.add_job(
            my_custom_job,
            'cron',
            hour=9,
            minute=30,
            args=[self.database, self.telegram_bot],
            id='my_custom_job_daily',
            max_instances=1,
            replace_existing=True,
        )
        
        logger.info("Custom jobs scheduled")
```

---

## 7. Database Schema Changes

### Step 1: Create Migration Script

`scripts/migrations/002_add_custom_table.sql`:

```sql
-- Migration: Add custom_table
-- Date: 2026-04-01
-- Description: Stores custom data

CREATE TABLE IF NOT EXISTS custom_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    timestamp INTEGER NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL,
    metadata TEXT,  -- JSON string
    UNIQUE(symbol, timestamp, metric_name)
);

CREATE INDEX IF NOT EXISTS idx_custom_symbol 
ON custom_data(symbol);

CREATE INDEX IF NOT EXISTS idx_custom_timestamp 
ON custom_data(timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_custom_metric 
ON custom_data(metric_name);
```

### Step 2: Add Database Methods

Update `data/database.py`:

```python
class Database:
    def store_custom_data(self, symbol: str, metric_name: str, 
                         metric_value: float, metadata: dict = None):
        """
        Store custom metric data.
        
        Args:
            symbol: Trading symbol
            metric_name: Name of the metric
            metric_value: Metric value
            metadata: Optional metadata dict
        """
        import json
        
        query = """
            INSERT OR REPLACE INTO custom_data
            (symbol, timestamp, metric_name, metric_value, metadata)
            VALUES (?, ?, ?, ?, ?)
        """
        
        self.execute(query, (
            symbol,
            int(time.time()),
            metric_name,
            metric_value,
            json.dumps(metadata) if metadata else None,
        ))
    
    def get_custom_data(self, symbol: str, metric_name: str, 
                       hours: int = 24) -> list:
        """
        Retrieve custom data for a symbol and metric.
        
        Args:
            symbol: Trading symbol
            metric_name: Metric name
            hours: Hours of history to retrieve
            
        Returns:
            List of dicts with timestamp, value, metadata
        """
        import json
        
        since = int(time.time()) - (hours * 3600)
        
        query = """
            SELECT timestamp, metric_value, metadata
            FROM custom_data
            WHERE symbol = ? AND metric_name = ? AND timestamp >= ?
            ORDER BY timestamp DESC
        """
        
        rows = self.fetch_all(query, (symbol, metric_name, since))
        
        return [
            {
                'timestamp': row[0],
                'value': row[1],
                'metadata': json.loads(row[2]) if row[2] else None,
            }
            for row in rows
        ]
```

### Step 3: Run Migration

```bash
# Apply migration
sqlite3 data/crypto_bot.db < scripts/migrations/002_add_custom_table.sql

# Verify
sqlite3 data/crypto_bot.db ".tables"
```

---

## 8. Testing Your Patch

### Unit Tests

```python
# tests/test_my_patch.py
import pytest
from my_module import MyClass


def test_basic_functionality():
    """Test basic functionality."""
    obj = MyClass()
    result = obj.do_something()
    assert result is not None


def test_error_handling():
    """Test error handling."""
    obj = MyClass()
    with pytest.raises(ValueError):
        obj.do_something_invalid()


@pytest.mark.asyncio
async def test_async_functionality():
    """Test async functionality."""
    obj = MyClass()
    result = await obj.do_something_async()
    assert result is not None
```

### Integration Tests

```python
# tests/integration/test_my_integration.py
import pytest
from config import BotConfig
from data import Database
from my_module import MyClass


@pytest.fixture
def test_database():
    """Create test database."""
    db = Database(":memory:")
    db.init_db()
    yield db
    db.close()


def test_integration_with_database(test_database):
    """Test integration with database."""
    obj = MyClass(test_database)
    obj.store_data("BTC/USD", {"value": 100})
    
    result = test_database.fetch_one(
        "SELECT * FROM my_table WHERE symbol = ?",
        ("BTC/USD",)
    )
    
    assert result is not None
```

### Run Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=html

# Run specific test file
pytest tests/test_my_patch.py -v

# Run tests matching pattern
pytest tests/ -k "test_my" -v
```

---

## 9. Code Quality Standards

### Python Style Guide

Follow PEP 8 with these additions:

```python
# Maximum line length
max_line_length = 100

# Imports order
import os                    # Standard library
import sys

import pandas as pd          # Third-party
import numpy as np

from config import logger    # Local imports
from data import Database
```

### Docstring Format

```python
def my_function(arg1: str, arg2: int = 0) -> dict:
    """
    Short one-line description.
    
    Longer description if needed. Explain what the function does,
    any important behavior, and edge cases.
    
    Args:
        arg1: Description of arg1
        arg2: Description of arg2 (default: 0)
        
    Returns:
        Dict with keys 'result' and 'status'
        
    Raises:
        ValueError: If arg1 is empty
        RuntimeError: If operation fails
        
    Example:
        >>> result = my_function("test", 42)
        >>> print(result['status'])
        'success'
    """
    pass
```

### Type Hints

```python
from typing import Dict, List, Optional, Tuple, Union

def process_data(
    symbols: List[str],
    config: Dict[str, any],
    timeout: Optional[int] = None,
) -> Tuple[bool, str]:
    """Process data with type hints."""
    pass
```

### Error Handling

```python
def risky_operation():
    """Operation that might fail."""
    try:
        # Main logic
        result = do_something()
        
    except ValueError as e:
        logger.error(f"Invalid value: {e}")
        return None
        
    except requests.RequestException as e:
        logger.error(f"API request failed: {e}")
        return None
        
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        return None
        
    finally:
        # Cleanup
        cleanup()
    
    return result
```

### Logging Best Practices

```python
from config import get_logger

logger = get_logger(__name__)

# Log levels
logger.debug("Detailed information for debugging")
logger.info("Confirmation that things are working")
logger.warning("Something unexpected happened")
logger.error("Error occurred, but function can continue")
logger.critical("Serious error, program may not continue")
logger.exception("Error with full traceback")

# Structured logging
logger.info(
    f"Processed {count} items in {duration:.2f}s "
    f"(rate: {count/duration:.1f} items/s)"
)
```

---

## 10. Patch Submission Checklist

Before submitting your patch, verify:

### Code Quality
- [ ] All functions have docstrings
- [ ] Type hints are used for function signatures
- [ ] Code follows PEP 8 style guide
- [ ] No hardcoded credentials or secrets
- [ ] Error handling is implemented
- [ ] Logging is comprehensive

### Testing
- [ ] Unit tests are written and passing
- [ ] Integration tests are written (if applicable)
- [ ] Code coverage is > 80%
- [ ] Edge cases are tested
- [ ] Error conditions are tested

### Documentation
- [ ] README updated (if adding user-facing features)
- [ ] CAPABILITIES.md updated (if adding new capabilities)
- [ ] Inline code comments for complex logic
- [ ] Configuration options documented in .env.example

### Integration
- [ ] Configuration added to settings.py
- [ ] Environment variables added to .env.example
- [ ] Database migrations created (if schema changes)
- [ ] Scheduler jobs added (if needed)
- [ ] Logging configured

### Security
- [ ] No credentials committed
- [ ] Input validation implemented
- [ ] Rate limiting considered
- [ ] API keys stored securely

### Performance
- [ ] No blocking operations in async code
- [ ] Database queries are indexed
- [ ] API calls are rate-limited
- [ ] Memory usage is reasonable

---

## Additional Resources

### Project Structure Reference
```
blockChainBot/
├── analysis/          # Technical analysis, AI, signals
├── config/            # Configuration management
├── data/              # Data fetching and storage
├── notifications/     # Telegram, Discord, etc.
├── schedulers/        # Job scheduling
├── scripts/           # Entry points and utilities
├── state/             # Runtime state (JSON files)
├── tests/             # Unit and integration tests
├── trading/           # Phase 2: Trading engine
└── logs/              # Log files (gitignored)
```

### Useful Commands

```bash
# Check Python syntax
python3 -m py_compile file.py

# Run linter
flake8 . --max-line-length=100

# Format code
black . --line-length=100

# Check type hints
mypy . --ignore-missing-imports

# Run tests with verbose output
pytest -vv

# Generate test coverage report
pytest --cov=. --cov-report=html
open htmlcov/index.html
```

---

## Getting Help

If you encounter issues while integrating your patch:

1. Check existing code for similar implementations
2. Review error logs in `logs/` directory
3. Run tests to identify failures
4. Check API documentation for external services
5. Contact the maintainer

---

**Happy Coding! 🚀**
