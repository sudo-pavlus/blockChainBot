"""
Report Generation Module for Crypto Trading Bot.

Provides ReportGenerator class that orchestrates AI-powered market reports
by aggregating data from all sources (market, technical, sentiment, on-chain)
and using ClaudeClient to generate natural language analysis.
"""

import logging
from typing import Dict, Optional, List, Any
from datetime import datetime

from analysis.ai_analysis import ClaudeClient
from analysis.signals import SignalGenerator
from analysis.technical import TechnicalIndicators
from data.market_data import ExchangeManager
from data.database import Database
from data.persistence import DataPersistence
from config.settings import SignalConfig

# Try to import optional dependencies
try:
    from analysis.sentiment_analysis import SentimentAnalyzer
    _sentiment_available = True
except ImportError:
    _sentiment_available = False

try:
    from analysis.onchain_signals import OnChainSignalProcessor
    _onchain_available = True
except ImportError:
    _onchain_available = False

# Configure logging
logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    Orchestrates AI-powered market report generation.
    
    Aggregates data from all sources (market data, technical indicators,
    sentiment analysis, on-chain signals) and uses Claude AI to generate
    natural language reports formatted for Telegram delivery.
    """
    
    def __init__(self, exchange_manager: Optional[ExchangeManager] = None):
        """
        Initialize ReportGenerator with required dependencies.
        
        Args:
            exchange_manager: ExchangeManager instance for market data.
                             If None, will be instantiated internally.
        """
        try:
            self.claude_client = ClaudeClient()
            logger.info("Claude client initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Claude client: {e}")
            self.claude_client = None
        
        self.exchange_manager = exchange_manager
        self.signal_generator = SignalGenerator()
        self.technical_indicators = TechnicalIndicators()
        
        # Initialize optional components
        self.sentiment_analyzer = None
        if _sentiment_available:
            try:
                self.sentiment_analyzer = SentimentAnalyzer()
                logger.info("Sentiment analyzer initialized")
            except Exception as e:
                logger.warning(f"Sentiment analyzer initialization failed: {e}")
        
        self.onchain_processor = None
        if _onchain_available:
            try:
                self.onchain_processor = OnChainSignalProcessor()
                logger.info("On-chain signal processor initialized")
            except Exception as e:
                logger.warning(f"On-chain processor initialization failed: {e}")
    
    def generate_briefing(self) -> str:
        """
        Generate a 4-hourly market briefing report.
        
        Returns:
            Formatted briefing report as string, suitable for Telegram delivery
        """
        logger.info("Generating market briefing report")
        
        try:
            # Collect market data
            market_data = self._collect_market_data(
                time_period="4 hours",
                include_signals=True,
                include_sentiment=True,
                include_onchain=True
            )
            
            if not self.claude_client:
                return self._generate_fallback_briefing(market_data)
            
            # Generate briefing using Claude
            briefing = self.claude_client.generate_report(
                analysis_type="briefing",
                data=market_data
            )
            
            # Format for Telegram
            formatted_report = self._format_for_telegram(briefing)
            
            logger.info("Briefing report generated successfully")
            return formatted_report
        
        except Exception as e:
            logger.error(f"Error generating briefing: {e}")
            return self._generate_fallback_briefing({})
    
    def generate_opening_report(self) -> str:
        """
        Generate a market opening report for start of trading day.
        
        Returns:
            Formatted opening report as string, suitable for Telegram delivery
        """
        logger.info("Generating market opening report")
        
        try:
            # Collect market data with focus on overnight moves
            market_data = self._collect_market_data(
                time_period="overnight",
                include_signals=True,
                include_sentiment=True,
                include_onchain=True
            )
            
            if not self.claude_client:
                return self._generate_fallback_opening_report(market_data)
            
            # Generate opening report using Claude
            opening_report = self.claude_client.generate_report(
                analysis_type="opening",
                data=market_data
            )
            
            # Format for Telegram
            formatted_report = self._format_for_telegram(opening_report)
            
            logger.info("Opening report generated successfully")
            return formatted_report
        
        except Exception as e:
            logger.error(f"Error generating opening report: {e}")
            return self._generate_fallback_opening_report({})
    
    def generate_closing_report(self) -> str:
        """
        Generate an end-of-day closing report with risk analysis.
        
        Returns:
            Formatted closing report as string, suitable for Telegram delivery
        """
        logger.info("Generating market closing report")
        
        try:
            # Collect market data for the full day
            market_data = self._collect_market_data(
                time_period="today",
                include_signals=True,
                include_sentiment=True,
                include_onchain=True
            )
            
            if not self.claude_client:
                return self._generate_fallback_closing_report(market_data)
            
            # Generate closing report using Claude
            closing_report = self.claude_client.generate_report(
                analysis_type="closing",
                data=market_data
            )
            
            # Format for Telegram
            formatted_report = self._format_for_telegram(closing_report)
            
            logger.info("Closing report generated successfully")
            return formatted_report
        
        except Exception as e:
            logger.error(f"Error generating closing report: {e}")
            return self._generate_fallback_closing_report({})
    
    def _collect_market_data(
        self,
        time_period: str = "24 hours",
        include_signals: bool = True,
        include_sentiment: bool = True,
        include_onchain: bool = True
    ) -> Dict[str, Any]:
        """
        Aggregate market data from all available sources.
        
        Collects data from:
        - Market data (prices, OHLCV)
        - Database (candles, signals)
        - Technical indicators
        - Signal generator (BUY/SELL/HOLD)
        - Sentiment analysis
        - On-chain signals
        - Signal memory (previous signals)
        
        Args:
            time_period: Period for data collection
            include_signals: Whether to include technical signals
            include_sentiment: Whether to include sentiment analysis
            include_onchain: Whether to include on-chain data
        
        Returns:
            Dictionary containing aggregated market data
        """
        logger.info(f"Collecting market data for period: {time_period}")
        
        market_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "time_period": time_period,
            "sources": []
        }
        
        # 1. Get market data from exchange manager
        try:
            if self.exchange_manager:
                price_data = self._get_price_data()
                if price_data:
                    market_data["price_data"] = price_data
                    market_data["sources"].append("exchange_manager")
                    logger.debug("Price data collected from exchange manager")
        except Exception as e:
            logger.warning(f"Failed to get price data: {e}")
        
        # 2. Get candles and signals from database
        try:
            candle_data = self._get_candle_data()
            if candle_data:
                market_data["candle_data"] = candle_data
                market_data["sources"].append("database")
                logger.debug("Candle data collected from database")
        except Exception as e:
            logger.warning(f"Failed to get candle data: {e}")
        
        # 3. Get technical indicators
        try:
            if include_signals:
                technical_data = self._get_technical_indicators()
                if technical_data:
                    market_data["technical_indicators"] = technical_data
                    market_data["sources"].append("technical_indicators")
                    logger.debug("Technical indicators collected")
                
                # Get signals from signal generator
                signals_data = self._get_signal_data()
                if signals_data:
                    market_data["signals"] = signals_data
                    market_data["sources"].append("signal_generator")
                    logger.debug("Signals collected")
        except Exception as e:
            logger.warning(f"Failed to get technical data: {e}")
        
        # 4. Get sentiment analysis
        try:
            if include_sentiment and self.sentiment_analyzer:
                sentiment_data = self._get_sentiment_data()
                if sentiment_data:
                    market_data["sentiment"] = sentiment_data
                    market_data["sources"].append("sentiment_analyzer")
                    logger.debug("Sentiment data collected")
        except Exception as e:
            logger.warning(f"Failed to get sentiment data: {e}")
        
        # 5. Get on-chain signals
        try:
            if include_onchain and self.onchain_processor:
                onchain_data = self._get_onchain_data()
                if onchain_data:
                    market_data["onchain"] = onchain_data
                    market_data["sources"].append("onchain_processor")
                    logger.debug("On-chain data collected")
        except Exception as e:
            logger.warning(f"Failed to get on-chain data: {e}")
        
        # 6. Get previous signals from database
        try:
            previous_signals = self._get_previous_signals()
            if previous_signals:
                market_data["previous_signals"] = previous_signals
                logger.debug("Previous signals collected")
        except Exception as e:
            logger.warning(f"Failed to get previous signals: {e}")
        
        logger.info(f"Market data collection complete. Sources: {market_data['sources']}")
        return market_data
    
    def _get_price_data(self) -> Optional[Dict[str, Any]]:
        """Get current price data from exchange manager."""
        try:
            if not self.exchange_manager:
                return None
            
            # This would depend on the actual ExchangeManager API
            # For now, return a structure that would be filled in
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "btc_dominance": None,
                "total_market_cap": None,
                "symbols": {}
            }
        except Exception as e:
            logger.warning(f"Error getting price data: {e}")
            return None
    
    def _get_candle_data(self) -> Optional[Dict[str, Any]]:
        """Get candle data from database."""
        try:
            db = Database()
            candles = db.get_candles(limit=100)
            
            if not candles:
                return None
            
            return {
                "count": len(candles),
                "latest": candles[-1] if candles else None,
                "period": "recent"
            }
        except Exception as e:
            logger.warning(f"Error getting candle data: {e}")
            return None
    
    def _get_technical_indicators(self) -> Optional[Dict[str, Any]]:
        """Get technical indicators for major symbols."""
        try:
            # This would be populated with actual indicator data
            # from historical price data
            return {
                "rsi": {},
                "macd": {},
                "moving_averages": {},
                "bollinger_bands": {},
                "volume": {}
            }
        except Exception as e:
            logger.warning(f"Error getting technical indicators: {e}")
            return None
    
    def _get_signal_data(self) -> Optional[Dict[str, Any]]:
        """Get signals from the signal generator."""
        try:
            db = Database()
            signals = db.get_signals(limit=50)
            
            if not signals:
                return None
            
            # Aggregate signals by status
            signals_summary = {
                "strong_buy": 0,
                "buy": 0,
                "hold": 0,
                "sell": 0,
                "strong_sell": 0,
                "total": len(signals),
                "latest": signals[-1] if signals else None
            }
            
            for signal in signals:
                signal_type = signal.get("signal", "").upper() if signal else ""
                if signal_type in signals_summary:
                    signals_summary[signal_type] += 1
            
            return signals_summary
        except Exception as e:
            logger.warning(f"Error getting signal data: {e}")
            return None
    
    def _get_sentiment_data(self) -> Optional[Dict[str, Any]]:
        """Get sentiment analysis data."""
        try:
            if not self.sentiment_analyzer:
                return None
            
            sentiment_data = {}
            
            # Get Reddit sentiment
            try:
                reddit_sentiment = self.sentiment_analyzer.analyze_reddit_sentiment()
                if reddit_sentiment:
                    sentiment_data["reddit"] = reddit_sentiment
            except Exception as e:
                logger.debug(f"Reddit sentiment unavailable: {e}")
            
            # Get news sentiment
            try:
                news_sentiment = self.sentiment_analyzer.analyze_news_sentiment()
                if news_sentiment:
                    sentiment_data["news"] = news_sentiment
            except Exception as e:
                logger.debug(f"News sentiment unavailable: {e}")
            
            # Get fear & greed index
            try:
                fgi = self.sentiment_analyzer.get_fear_greed_impact()
                if fgi:
                    sentiment_data["fear_greed_index"] = fgi
            except Exception as e:
                logger.debug(f"Fear & greed index unavailable: {e}")
            
            return sentiment_data if sentiment_data else None
        except Exception as e:
            logger.warning(f"Error getting sentiment data: {e}")
            return None
    
    def _get_onchain_data(self) -> Optional[Dict[str, Any]]:
        """Get on-chain analysis data."""
        try:
            if not self.onchain_processor:
                return None
            
            # Get full on-chain analysis
            onchain_analysis = self.onchain_processor.process_full_analysis()
            
            return onchain_analysis if onchain_analysis else None
        except Exception as e:
            logger.warning(f"Error getting on-chain data: {e}")
            return None
    
    def _get_previous_signals(self) -> Optional[Dict[str, Any]]:
        """Get previous signals from signal memory."""
        try:
            db = Database()
            # Get the most recent signal for each symbol
            previous_signals = {}
            
            signals = db.get_signals(limit=20)
            if signals:
                # Group by symbol and keep most recent
                for signal in signals:
                    symbol = signal.get("symbol", "")
                    if symbol and symbol not in previous_signals:
                        previous_signals[symbol] = signal
            
            return previous_signals if previous_signals else None
        except Exception as e:
            logger.warning(f"Error getting previous signals: {e}")
            return None
    
    def _format_for_telegram(self, report: str) -> str:
        """
        Format report for Telegram delivery with proper HTML/Markdown formatting.
        
        Applies consistent formatting, emoji usage, and structure for
        readability in Telegram.
        
        Args:
            report: Raw report text from Claude
        
        Returns:
            Formatted report suitable for Telegram
        """
        try:
            # The report from Claude should already be well-formatted
            # with emojis and proper structure. We just ensure it's clean.
            
            # Remove any extra whitespace at the beginning/end
            formatted = report.strip()
            
            # Ensure proper line breaks between sections
            # Double newlines for section separation
            formatted = formatted.replace("\n\n\n", "\n\n")
            
            # Add timestamp footer
            timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            footer = f"\n\n⏰ Report generated: {timestamp}"
            
            # Add disclaimer if not present
            if "⚠️" not in formatted and "DISCLAIMER" not in formatted:
                disclaimer = "\n\n⚠️ DISCLAIMER: For informational purposes only. Not financial advice."
                formatted = formatted + disclaimer
            
            formatted = formatted + footer
            
            return formatted
        except Exception as e:
            logger.warning(f"Error formatting report for Telegram: {e}")
            return report
    
    def _generate_fallback_briefing(self, data: Dict[str, Any]) -> str:
        """
        Generate fallback briefing when Claude API is unavailable.
        
        Args:
            data: Market data dictionary
        
        Returns:
            Basic briefing report
        """
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        
        return f"""📋 MARKET BRIEFING
        
⏰ {timestamp}

⚠️ NOTE: Claude AI analysis unavailable. Basic briefing provided.

📊 MARKET OVERVIEW
- Data collection in progress
- Technical analysis available
- Sentiment analysis available if configured

🔄 DATA SOURCES AVAILABLE
{', '.join(data.get('sources', ['none']))}

⚠️ DISCLAIMER: For informational purposes only. Not financial advice.
"""
    
    def _generate_fallback_opening_report(self, data: Dict[str, Any]) -> str:
        """
        Generate fallback opening report when Claude API is unavailable.
        
        Args:
            data: Market data dictionary
        
        Returns:
            Basic opening report
        """
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        
        return f"""📊 MARKET OPENING REPORT
        
⏰ {timestamp}

⚠️ NOTE: Claude AI analysis unavailable. Basic report provided.

📊 MARKET STATUS
- Market data collecting
- Ready for trading session
- Review technical indicators manually

📈 KEY MONITORING POINTS
- Check support/resistance levels
- Monitor volume patterns
- Watch for overnight gaps

⚠️ DISCLAIMER: For informational purposes only. Not financial advice.
"""
    
    def _generate_fallback_closing_report(self, data: Dict[str, Any]) -> str:
        """
        Generate fallback closing report when Claude API is unavailable.
        
        Args:
            data: Market data dictionary
        
        Returns:
            Basic closing report
        """
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        
        return f"""📊 MARKET CLOSING REPORT
        
⏰ {timestamp}

⚠️ NOTE: Claude AI analysis unavailable. Basic report provided.

📊 DAILY SUMMARY
- Market session completed
- Data available for review
- Check signal changes

🔮 PREPARATION FOR TOMORROW
- Review overnight levels
- Check economic calendar
- Monitor for gaps at open

⚠️ DISCLAIMER: For informational purposes only. Not financial advice.
"""
