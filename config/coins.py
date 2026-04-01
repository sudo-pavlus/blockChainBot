"""
Top 20 cryptocurrency definitions by market cap.
Includes symbol mappings for different exchanges.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class CryptoAsset:
    """Represents a cryptocurrency asset."""
    
    symbol: str              # Primary symbol (e.g., BTC)
    name: str                # Full name (e.g., Bitcoin)
    
    # Exchange-specific symbols (some exchanges use different formats)
    binance_symbol: str      # Binance format (e.g., BTCUSDT)
    coinbase_symbol: str     # Coinbase format (e.g., BTC-USD)
    kraken_symbol: str       # Kraken format (e.g., XXBTZUSD)
    
    # Metadata
    category: str            # e.g., "Layer 1", "DeFi", "Meme"
    is_stablecoin: bool = False
    
    # On-chain tracking
    blockchain: Optional[str] = None  # Primary blockchain
    contract_address: Optional[str] = None  # For tokens


# Top 20 cryptocurrencies by market cap (as of 2026)
TOP_20_CRYPTOS: list[CryptoAsset] = [
    CryptoAsset(
        symbol="BTC",
        name="Bitcoin",
        binance_symbol="BTCUSDT",
        coinbase_symbol="BTC-USD",
        kraken_symbol="XXBTZUSD",
        category="Layer 1",
        blockchain="bitcoin",
    ),
    CryptoAsset(
        symbol="ETH",
        name="Ethereum",
        binance_symbol="ETHUSDT",
        coinbase_symbol="ETH-USD",
        kraken_symbol="XETHZUSD",
        category="Layer 1",
        blockchain="ethereum",
    ),
    CryptoAsset(
        symbol="BNB",
        name="BNB",
        binance_symbol="BNBUSDT",
        coinbase_symbol="BNB-USD",
        kraken_symbol="BNBUSD",
        category="Layer 1",
        blockchain="bsc",
    ),
    CryptoAsset(
        symbol="SOL",
        name="Solana",
        binance_symbol="SOLUSDT",
        coinbase_symbol="SOL-USD",
        kraken_symbol="SOLUSD",
        category="Layer 1",
        blockchain="solana",
    ),
    CryptoAsset(
        symbol="XRP",
        name="XRP",
        binance_symbol="XRPUSDT",
        coinbase_symbol="XRP-USD",
        kraken_symbol="XXRPZUSD",
        category="Payment",
        blockchain="xrpl",
    ),
    CryptoAsset(
        symbol="USDC",
        name="USD Coin",
        binance_symbol="USDCUSDT",
        coinbase_symbol="USDC-USD",
        kraken_symbol="USDCUSD",
        category="Stablecoin",
        is_stablecoin=True,
        blockchain="ethereum",
        contract_address="0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",
    ),
    CryptoAsset(
        symbol="ADA",
        name="Cardano",
        binance_symbol="ADAUSDT",
        coinbase_symbol="ADA-USD",
        kraken_symbol="ADAUSD",
        category="Layer 1",
        blockchain="cardano",
    ),
    CryptoAsset(
        symbol="AVAX",
        name="Avalanche",
        binance_symbol="AVAXUSDT",
        coinbase_symbol="AVAX-USD",
        kraken_symbol="AVAXUSD",
        category="Layer 1",
        blockchain="avalanche",
    ),
    CryptoAsset(
        symbol="DOGE",
        name="Dogecoin",
        binance_symbol="DOGEUSDT",
        coinbase_symbol="DOGE-USD",
        kraken_symbol="XDGUSD",
        category="Meme",
        blockchain="dogecoin",
    ),
    CryptoAsset(
        symbol="DOT",
        name="Polkadot",
        binance_symbol="DOTUSDT",
        coinbase_symbol="DOT-USD",
        kraken_symbol="DOTUSD",
        category="Layer 0",
        blockchain="polkadot",
    ),
    CryptoAsset(
        symbol="TRX",
        name="TRON",
        binance_symbol="TRXUSDT",
        coinbase_symbol="TRX-USD",
        kraken_symbol="TRXUSD",
        category="Layer 1",
        blockchain="tron",
    ),
    CryptoAsset(
        symbol="LINK",
        name="Chainlink",
        binance_symbol="LINKUSDT",
        coinbase_symbol="LINK-USD",
        kraken_symbol="LINKUSD",
        category="Oracle",
        blockchain="ethereum",
        contract_address="0x514910771af9ca656af840dff83e8264ecf986ca",
    ),
    CryptoAsset(
        symbol="TON",
        name="Toncoin",
        binance_symbol="TONUSDT",
        coinbase_symbol="TON-USD",
        kraken_symbol="TONUSD",
        category="Layer 1",
        blockchain="ton",
    ),
    CryptoAsset(
        symbol="MATIC",
        name="Polygon",
        binance_symbol="MATICUSDT",
        coinbase_symbol="MATIC-USD",
        kraken_symbol="MATICUSD",
        category="Layer 2",
        blockchain="polygon",
    ),
    CryptoAsset(
        symbol="SHIB",
        name="Shiba Inu",
        binance_symbol="SHIBUSDT",
        coinbase_symbol="SHIB-USD",
        kraken_symbol="SHIBUSD",
        category="Meme",
        blockchain="ethereum",
        contract_address="0x95ad61b0a150d79219dcf64e1e6cc01f0b64c4ce",
    ),
    CryptoAsset(
        symbol="LTC",
        name="Litecoin",
        binance_symbol="LTCUSDT",
        coinbase_symbol="LTC-USD",
        kraken_symbol="XLTCZUSD",
        category="Payment",
        blockchain="litecoin",
    ),
    CryptoAsset(
        symbol="BCH",
        name="Bitcoin Cash",
        binance_symbol="BCHUSDT",
        coinbase_symbol="BCH-USD",
        kraken_symbol="BCHUSD",
        category="Payment",
        blockchain="bitcoincash",
    ),
    CryptoAsset(
        symbol="UNI",
        name="Uniswap",
        binance_symbol="UNIUSDT",
        coinbase_symbol="UNI-USD",
        kraken_symbol="UNIUSD",
        category="DeFi",
        blockchain="ethereum",
        contract_address="0x1f9840a85d5af5bf1d1762f925bdaddc4201f984",
    ),
    CryptoAsset(
        symbol="ATOM",
        name="Cosmos",
        binance_symbol="ATOMUSDT",
        coinbase_symbol="ATOM-USD",
        kraken_symbol="ATOMUSD",
        category="Layer 0",
        blockchain="cosmos",
    ),
    CryptoAsset(
        symbol="XMR",
        name="Monero",
        binance_symbol="XMRUSDT",
        coinbase_symbol="XMR-USD",  # Note: May not be available
        kraken_symbol="XXMRZUSD",
        category="Privacy",
        blockchain="monero",
    ),
]


def get_symbols() -> list[str]:
    """Get list of all tracked symbols."""
    return [crypto.symbol for crypto in TOP_20_CRYPTOS]


def get_non_stablecoin_symbols() -> list[str]:
    """Get symbols excluding stablecoins (for analysis purposes)."""
    return [crypto.symbol for crypto in TOP_20_CRYPTOS if not crypto.is_stablecoin]


def get_crypto_by_symbol(symbol: str) -> Optional[CryptoAsset]:
    """Look up crypto by symbol."""
    symbol = symbol.upper()
    for crypto in TOP_20_CRYPTOS:
        if crypto.symbol == symbol:
            return crypto
    return None


def get_exchange_symbol(symbol: str, exchange: str) -> Optional[str]:
    """
    Get the exchange-specific symbol format.
    
    Args:
        symbol: Standard symbol (e.g., BTC)
        exchange: Exchange name (binance, coinbase, kraken)
    
    Returns:
        Exchange-specific symbol or None if not found
    """
    crypto = get_crypto_by_symbol(symbol)
    if not crypto:
        return None
    
    exchange = exchange.lower()
    if exchange == "binance":
        return crypto.binance_symbol
    elif exchange == "coinbase":
        return crypto.coinbase_symbol
    elif exchange == "kraken":
        return crypto.kraken_symbol
    
    return None


def get_cryptos_by_category(category: str) -> list[CryptoAsset]:
    """Get all cryptos in a specific category."""
    return [c for c in TOP_20_CRYPTOS if c.category.lower() == category.lower()]


# Categories for reference
CATEGORIES = [
    "Layer 1",      # Base blockchains (BTC, ETH, SOL, etc.)
    "Layer 2",      # Scaling solutions (MATIC)
    "Layer 0",      # Cross-chain (DOT, ATOM)
    "Payment",      # Payment-focused (XRP, LTC, BCH)
    "DeFi",         # Decentralized finance (UNI)
    "Oracle",       # Data oracles (LINK)
    "Meme",         # Meme coins (DOGE, SHIB)
    "Privacy",      # Privacy coins (XMR)
    "Stablecoin",   # Stablecoins (USDC)
]
