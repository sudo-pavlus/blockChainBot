"""
Configuration settings for the Crypto Trading Bot.
Loads from environment variables with sensible defaults.
"""

import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATE_DIR = BASE_DIR / "state"
LOGS_DIR = Path(os.getenv("LOG_DIR", BASE_DIR / "logs"))

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True)
STATE_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)


class ExchangeConfig:
    """Exchange API configuration."""
    
    BINANCE_API_KEY: str = os.getenv("BINANCE_API_KEY", "")
    BINANCE_SECRET: str = os.getenv("BINANCE_SECRET", "")
    
    COINBASE_API_KEY: str = os.getenv("COINBASE_API_KEY", "")
    COINBASE_SECRET: str = os.getenv("COINBASE_SECRET", "")
    
    KRAKEN_API_KEY: str = os.getenv("KRAKEN_API_KEY", "")
    KRAKEN_SECRET: str = os.getenv("KRAKEN_SECRET", "")
    
    # Rate limiting
    REQUEST_DELAY_MS: int = 50  # Delay between requests in milliseconds
    MAX_RETRIES: int = 3
    RETRY_DELAY_SECONDS: int = 5


class AIConfig:
    """Anthropic Claude API configuration."""
    
    API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    
    # Model selection
    PLANNING_MODEL: str = "claude-sonnet-4-20250514"  # For complex analysis
    EXECUTION_MODEL: str = "claude-sonnet-4-20250514"  # For routine tasks
    
    # Token limits
    MAX_INPUT_TOKENS: int = 8000
    MAX_OUTPUT_TOKENS: int = 2000
    
    # Temperature (0 = deterministic, 1 = creative)
    TEMPERATURE: float = 0.3


class TelegramConfig:
    """Telegram Bot configuration."""
    
    BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
    
    # Message settings
    PARSE_MODE: str = "HTML"
    MAX_MESSAGE_LENGTH: int = 4096


class RedditConfig:
    """Reddit API configuration."""
    
    CLIENT_ID: str = os.getenv("REDDIT_CLIENT_ID", "")
    CLIENT_SECRET: str = os.getenv("REDDIT_CLIENT_SECRET", "")
    USER_AGENT: str = os.getenv("REDDIT_USER_AGENT", "CryptoBot/1.0")
    
    # Subreddits to monitor
    SUBREDDITS: list[str] = [
        "cryptocurrency",
        "bitcoin",
        "ethereum",
        "CryptoMarkets",
        "altcoin",
    ]
    
    # Fetch limits
    POST_LIMIT: int = 50
    COMMENT_LIMIT: int = 100


class DatabaseConfig:
    """SQLite database configuration."""
    
    PATH: Path = Path(os.getenv("DATABASE_PATH", DATA_DIR / "crypto_bot.db"))
    
    # Connection pool settings (SQLite is single-threaded but we use connection pooling pattern)
    TIMEOUT_SECONDS: int = 30
    
    # Data retention
    CANDLE_RETENTION_DAYS: int = 365
    SIGNAL_RETENTION_DAYS: int = 90
    ALERT_RETENTION_DAYS: int = 30


class BotConfig:
    """General bot settings."""
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Market monitoring
    MARKET_UPDATE_INTERVAL: int = int(os.getenv("MARKET_UPDATE_INTERVAL", "60"))
    
    # Alert thresholds
    PRICE_ALERT_THRESHOLD: float = float(os.getenv("PRICE_ALERT_THRESHOLD", "5.0"))
    VOLUME_ALERT_MULTIPLIER: float = float(os.getenv("VOLUME_ALERT_MULTIPLIER", "3.0"))
    
    # Briefing schedule (hours in 24h format)
    BRIEFING_HOURS: list[int] = [
        int(h) for h in os.getenv("BRIEFING_HOURS", "6,10,14,18,22").split(",")
    ]
    
    # Timeframes to track
    TIMEFRAMES: list[str] = ["1m", "5m", "15m", "1h", "4h", "1d"]
    
    # Default timeframe for analysis
    DEFAULT_TIMEFRAME: str = "1h"


class IndicatorConfig:
    """Technical indicator parameters."""
    
    # RSI
    RSI_PERIOD: int = 14
    RSI_OVERSOLD: int = 30
    RSI_OVERBOUGHT: int = 70
    
    # MACD
    MACD_FAST: int = 12
    MACD_SLOW: int = 26
    MACD_SIGNAL: int = 9
    
    # Bollinger Bands
    BB_PERIOD: int = 20
    BB_STD_DEV: float = 2.0
    
    # Moving Averages
    EMA_PERIODS: list[int] = [9, 21, 50, 200]
    SMA_PERIODS: list[int] = [20, 50, 200]
    
    # Stochastic RSI
    STOCH_RSI_PERIOD: int = 14
    STOCH_RSI_SMOOTH_K: int = 3
    STOCH_RSI_SMOOTH_D: int = 3
    
    # ATR
    ATR_PERIOD: int = 14
    
    # OBV - no parameters needed
    
    # Fibonacci
    FIBO_LOOKBACK: int = 100  # Candles to look back for swing high/low


class SignalConfig:
    """Signal scoring configuration."""
    
    # Score thresholds
    STRONG_BUY_THRESHOLD: int = 4
    BUY_THRESHOLD: int = 2
    SELL_THRESHOLD: int = -2
    STRONG_SELL_THRESHOLD: int = -4
    
    # Signal weights
    WEIGHTS = {
        "rsi_oversold": 2,
        "rsi_overbought": -2,
        "macd_bullish": 1,
        "macd_bearish": -1,
        "price_above_ma20": 1,
        "price_below_ma20": -1,
        "ma20_above_ma50": 1,
        "ma20_below_ma50": -1,
        "bb_lower_touch": 1,
        "bb_upper_touch": -1,
        "volume_spike_up": 1,
        "volume_spike_down": -1,
        "stoch_oversold": 1,
        "stoch_overbought": -1,
    }


class RSSConfig:
    """RSS feed configuration."""
    
    FEEDS: list[dict] = [
        {"name": "CoinDesk", "url": "https://www.coindesk.com/arc/outboundfeeds/rss/"},
        {"name": "CoinTelegraph", "url": "https://cointelegraph.com/rss"},
        {"name": "Bitcoin Magazine", "url": "https://bitcoinmagazine.com/feed"},
        {"name": "Decrypt", "url": "https://decrypt.co/feed"},
        {"name": "The Block", "url": "https://www.theblock.co/rss.xml"},
        {"name": "CryptoSlate", "url": "https://cryptoslate.com/feed/"},
    ]
    
    # Keywords to filter for
    KEYWORDS: list[str] = [
        # Major coins
        "bitcoin", "btc", "ethereum", "eth", "bnb", "solana", "sol",
        "xrp", "cardano", "ada", "dogecoin", "doge", "polkadot", "dot",
        # Market terms
        "bull", "bear", "rally", "crash", "dump", "pump", "breakout",
        "resistance", "support", "all-time high", "ath",
        # Events
        "halving", "merge", "upgrade", "hack", "exploit", "regulation",
        "sec", "etf", "institutional", "whale", "liquidation",
        # Sentiment
        "fear", "greed", "fomo", "fud",
    ]
    
    # Maximum age of news to consider (hours)
    MAX_AGE_HOURS: int = 24


class OnChainConfig:
    """On-chain data configuration."""
    
    # Blockchain.com API (no key required for basic endpoints)
    BLOCKCHAIN_COM_BASE_URL: str = "https://api.blockchain.info"
    
    # Blockchair API (free tier)
    BLOCKCHAIR_BASE_URL: str = "https://api.blockchair.com"
    
    # Alternative.me Fear & Greed Index
    FEAR_GREED_URL: str = "https://api.alternative.me/fng/"
    
    # Whale alert thresholds (in USD)
    WHALE_THRESHOLD_BTC: int = 1_000_000  # $1M
    WHALE_THRESHOLD_ETH: int = 500_000    # $500K


class RedisConfig:
    """Redis configuration for job queue system."""
    
    # Connection settings
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD", None)
    
    # Connection pool
    MAX_CONNECTIONS: int = int(os.getenv("REDIS_MAX_CONNECTIONS", "10"))
    
    # Job queue settings
    TOKEN_TTL_MINUTES: int = 80  # Twitter API token rotation period
    RETRY_MAX_ATTEMPTS: int = 3
    
    # Queue names (used by JobQueue)
    QUEUE_TWEETS: str = "queue:tweets"
    QUEUE_PROFILES: str = "queue:profiles"
    QUEUE_HASHTAGS: str = "queue:hashtags"
    QUEUE_RETRY: str = "queue:retry"


class PostgreSQLConfig:
    """PostgreSQL database configuration for Twitter scraper data."""
    
    # Connection settings
    HOST: str = os.getenv("POSTGRES_HOST", "localhost")
    PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))
    DATABASE: str = os.getenv("POSTGRES_DATABASE", "crypto_bot_twitter")
    USER: str = os.getenv("POSTGRES_USER", "crypto_bot")
    PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "")
    
    # Connection pool settings
    MAX_CONNECTIONS: int = int(os.getenv("POSTGRES_MAX_CONNECTIONS", "10"))
    CONNECT_TIMEOUT: int = int(os.getenv("POSTGRES_CONNECT_TIMEOUT", "10"))
    
    # Data retention settings
    TWEET_RETENTION_DAYS: int = int(os.getenv("TWEET_RETENTION_DAYS", "30"))
    PROFILE_RETENTION_DAYS: int = int(os.getenv("PROFILE_RETENTION_DAYS", "90"))
    JOB_LOG_RETENTION_DAYS: int = int(os.getenv("JOB_LOG_RETENTION_DAYS", "60"))


class ProxyConfig:
    """Residential proxy configuration for Twitter scraper and other sources."""
    
    # Load proxies from environment variable (comma-separated) or config file
    # Format: http://user:pass@host:port or socks5://user:pass@host:port
    PROXY_LIST: Optional[list[str]] = None
    
    # Path to proxies file (one proxy per line)
    PROXIES_FILE: str = os.getenv("PROXIES_FILE", "config/proxies.txt")
    
    # Enable proxy rotation for requests
    ENABLE_PROXY_ROTATION: bool = os.getenv("ENABLE_PROXY_ROTATION", "false").lower() == "true"
    
    # Number of failures before auto-banning a proxy
    BAN_THRESHOLD: int = int(os.getenv("PROXY_BAN_THRESHOLD", "3"))
    
    # Health check settings
    HEALTH_CHECK_ENABLED: bool = os.getenv("PROXY_HEALTH_CHECK_ENABLED", "true").lower() == "true"
    HEALTH_CHECK_INTERVAL: int = int(os.getenv("PROXY_HEALTH_CHECK_INTERVAL", "300"))  # 5 minutes
    HEALTH_CHECK_TIMEOUT: int = int(os.getenv("PROXY_HEALTH_CHECK_TIMEOUT", "10"))
    
    # HTTP status codes that trigger automatic banning
    AUTO_BAN_CODES: list[int] = [403, 429]  # Forbidden, Too Many Requests
    
    @classmethod
    def get_proxy_list(cls) -> Optional[list[str]]:
        """
        Get configured proxy list.
        
        Returns:
            List of proxy URLs or None if not configured
        """
        if cls.PROXY_LIST is not None:
            return cls.PROXY_LIST
        
        # Try environment variable
        env_proxies = os.getenv("PROXY_LIST", "").strip()
        if env_proxies:
            return [p.strip() for p in env_proxies.split(",") if p.strip()]
        
        # Try config file
        try:
            if os.path.exists(cls.PROXIES_FILE):
                with open(cls.PROXIES_FILE, "r") as f:
                    proxies = [
                        line.strip()
                        for line in f.readlines()
                        if line.strip() and not line.strip().startswith("#")
                    ]
                    if proxies:
                        return proxies
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to load proxies from {cls.PROXIES_FILE}: {e}")
        
        return None


# Convenience function to validate configuration
def validate_config() -> list[str]:
    """
    Validate that required configuration is present.
    Returns a list of missing/invalid configuration items.
    """
    issues = []
    
    # Check for at least one exchange API key
    has_exchange = any([
        ExchangeConfig.BINANCE_API_KEY,
        ExchangeConfig.COINBASE_API_KEY,
        ExchangeConfig.KRAKEN_API_KEY,
    ])
    if not has_exchange:
        issues.append("No exchange API keys configured (need at least one)")
    
    # Check Anthropic key
    if not AIConfig.API_KEY:
        issues.append("ANTHROPIC_API_KEY not set")
    
    # Check Telegram
    if not TelegramConfig.BOT_TOKEN:
        issues.append("TELEGRAM_BOT_TOKEN not set")
    if not TelegramConfig.CHAT_ID:
        issues.append("TELEGRAM_CHAT_ID not set")
    
    return issues
