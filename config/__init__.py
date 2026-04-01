"""Config package for Crypto Trading Bot."""

from config.settings import (
    BASE_DIR,
    DATA_DIR,
    STATE_DIR,
    LOGS_DIR,
    ExchangeConfig,
    AIConfig,
    TelegramConfig,
    RedditConfig,
    DatabaseConfig,
    BotConfig,
    IndicatorConfig,
    SignalConfig,
    RSSConfig,
    OnChainConfig,
    validate_config,
)
from config.coins import (
    CryptoAsset,
    TOP_20_CRYPTOS,
    get_symbols,
    get_non_stablecoin_symbols,
    get_crypto_by_symbol,
    get_exchange_symbol,
    get_cryptos_by_category,
    CATEGORIES,
)
from config.logging_config import (
    setup_logging,
    get_logger,
)

__all__ = [
    # Paths
    "BASE_DIR",
    "DATA_DIR",
    "STATE_DIR",
    "LOGS_DIR",
    # Config classes
    "ExchangeConfig",
    "AIConfig",
    "TelegramConfig",
    "RedditConfig",
    "DatabaseConfig",
    "BotConfig",
    "IndicatorConfig",
    "SignalConfig",
    "RSSConfig",
    "OnChainConfig",
    "validate_config",
    # Logging
    "setup_logging",
    "get_logger",
    # Coins
    "CryptoAsset",
    "TOP_20_CRYPTOS",
    "get_symbols",
    "get_non_stablecoin_symbols",
    "get_crypto_by_symbol",
    "get_exchange_symbol",
    "get_cryptos_by_category",
    "CATEGORIES",
]
