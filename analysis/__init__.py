"""
Analysis module for Crypto Trading Bot.
Provides market analysis, signal reasoning, sentiment analysis, report generation using Claude AI,
technical indicators, and on-chain signal processing for blockchain analysis.
"""

# Technical indicators (always available - no external dependencies)
from analysis.technical import (
    TechnicalIndicators,
    calculate_rsi,
    calculate_macd,
    calculate_bollinger_bands,
    calculate_ema,
    calculate_sma,
    calculate_atr,
    calculate_obv,
    calculate_stochastic_rsi,
)

# Signal scoring (always available - no external dependencies)
from analysis.signals import SignalGenerator

# Signal memory (always available - no external dependencies)
from analysis.signal_memory import SignalMemory

# AI analysis (requires anthropic library)
try:
    from analysis.ai_analysis import (
        ClaudeClient,
        MARKET_ANALYSIS_PROMPT,
        SIGNAL_REASONING_PROMPT,
        REPORT_BRIEFING_PROMPT,
        REPORT_OPENING_PROMPT,
        REPORT_CLOSING_PROMPT,
    )
    _ai_available = True
except ImportError:
    _ai_available = False

# Sentiment analysis (requires additional dependencies)
try:
    from analysis.sentiment_analysis import SentimentAnalyzer
    _sentiment_available = True
except ImportError:
    _sentiment_available = False

# On-chain signals (requires additional dependencies)
try:
    from analysis.onchain_signals import OnChainSignalProcessor
    _onchain_available = True
except ImportError:
    _onchain_available = False

# Report generation (requires Claude AI and other modules)
try:
    from analysis.report_generator import ReportGenerator
    _report_gen_available = True
except ImportError:
    _report_gen_available = False

__all__ = [
    # Technical indicators (always available)
    "TechnicalIndicators",
    "calculate_rsi",
    "calculate_macd",
    "calculate_bollinger_bands",
    "calculate_ema",
    "calculate_sma",
    "calculate_atr",
    "calculate_obv",
    "calculate_stochastic_rsi",
    # Signal scoring (always available)
    "SignalGenerator",
    # Signal memory (always available)
    "SignalMemory",
]

# Add optional modules to __all__ if available
if _ai_available:
    __all__.extend([
        "ClaudeClient",
        "MARKET_ANALYSIS_PROMPT",
        "SIGNAL_REASONING_PROMPT",
        "REPORT_BRIEFING_PROMPT",
        "REPORT_OPENING_PROMPT",
        "REPORT_CLOSING_PROMPT",
    ])

if _sentiment_available:
    __all__.append("SentimentAnalyzer")

if _onchain_available:
    __all__.append("OnChainSignalProcessor")

if _report_gen_available:
    __all__.append("ReportGenerator")
