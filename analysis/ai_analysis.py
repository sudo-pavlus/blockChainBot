"""
Claude AI Analysis Module for Crypto Trading Bot.
Provides market analysis, signal reasoning, and report generation using Anthropic's Claude API.
"""

import logging
import time
from typing import Optional
from functools import wraps

import anthropic

from config import AIConfig

# Configure logging
logger = logging.getLogger(__name__)


# Prompt Templates
MARKET_ANALYSIS_PROMPT = """
You are an expert crypto trading analyst specializing in technical analysis, on-chain metrics, and market microstructure.

⚠️ IMPORTANT DISCLAIMER: This analysis is for informational purposes only and is NOT financial advice. 
Users must conduct their own research and consult with financial advisors before making trading decisions.

MARKET DATA:
{market_data}

TECHNICAL SIGNALS:
{signals}

RECENT NEWS & EVENTS:
{news}

MARKET SENTIMENT:
{sentiment}

REQUIRED OUTPUT FORMAT:

1. 📊 MARKET OVERVIEW (2-3 sentences)
   - Current trend direction and strength (uptrend/downtrend/consolidation)
   - Overall volatility assessment

2. 🔄 SIGNAL CONSISTENCY ANALYSIS (Required section)
   - **For any signal changes from previous analysis**: Provide EXPLICIT justification
   - What technical or sentiment factors triggered the change?
   - What conditions would reverse this signal back?
   - Confidence level: HIGH / MEDIUM / LOW (with reasoning)

3. 📈 PER-COIN ANALYSIS
   - Key support and resistance levels with prices
   - SIGNAL: BUY / SELL / HOLD / STRONG_BUY / STRONG_SELL (with reasoning)
   - Technical evidence (RSI, MACD, moving averages, volume patterns)
   - On-chain anomalies if notable (whale movements, unusual volume spikes)
   - Entry/exit points if applicable

4. ⚠️ RISK ASSESSMENT
   - Primary risks (overbought/oversold conditions, low liquidity, volatility)
   - Stop-loss recommendations
   - Position sizing guidance (not specific amounts, general guidance only)
   - Highlighted anomalies: whale transfers, volume spikes, unusual patterns

5. 🎯 OPPORTUNITY RADAR (Coins Outside Portfolio)
   - 2-3 coins NOT in current portfolio showing BUY setup potential
   - Why they show promise (technical setup, sentiment shift, on-chain indicators)
   - Risk/reward profile for each

6. 📌 KEY LEVELS TO MONITOR
   - Critical price thresholds
   - Volume profiles
   - Resistance/support zones

Keep analysis focused and concise. Use technical terminology but ensure clarity.
Focus on technical and on-chain data interpretation, NOT price predictions.
"""

SIGNAL_REASONING_PROMPT = """
You are a crypto trading signal expert. Analyze and explain the reasoning behind trading signals with absolute clarity.

⚠️ IMPORTANT: This analysis is for informational purposes only and NOT financial advice.

SYMBOL: {symbol}
PREVIOUS SIGNAL: {previous_signal}
CURRENT INDICATORS:
{indicators}

REQUIRED OUTPUT FORMAT:

1. 📊 SIGNAL CHANGE ANALYSIS
   - Current Signal: BUY / SELL / HOLD / STRONG_BUY / STRONG_SELL / NO_SIGNAL
   - Has signal changed from previous? YES / NO
   - If CHANGED: Explicitly state what technical factors triggered the change
   - If SAME: Why conditions still support {previous_signal}?

2. 🔍 TECHNICAL EVIDENCE
   - RSI interpretation (overbought >70, oversold <30, neutral 40-60)
   - MACD signal: Bullish/bearish crossover? Histogram strength?
   - Moving average positioning: price above/below key MAs (20, 50, 200)
   - Volume analysis: Trend confirmation or weakening?
   - Candlestick patterns: Key reversals, continuations, or consolidation?

3. 💪 CONFIDENCE LEVEL ASSESSMENT
   - Confidence: HIGH (multiple indicators aligned) / MEDIUM (mixed signals) / LOW (unclear picture)
   - Reasoning: Which indicators provide strongest conviction?
   - Contradicting signals: Are there indicators going against the main signal?

4. ⚠️ KEY RISK FACTORS
   - Overbought/oversold extremes
   - Support/resistance nearness
   - Liquidity concerns
   - Historical volatility patterns
   - Macroeconomic or on-chain red flags

5. 🎯 ENTRY/EXIT STRATEGY (if applicable)
   - Optimal entry price/zone
   - Stop-loss placement (with reasoning)
   - Profit targets (conservative/moderate/aggressive)
   - Position timing: Immediate / Wait for confirmation / Accumulate on dips

6. 📌 REVERSAL CONDITIONS
   - What technical conditions would reverse this signal?
   - Key price levels that would negate the current setup?
   - Timeframe for monitoring?

Be thorough but concise. Focus on technical data interpretation.
Avoid price predictions; focus on probabilities and risk/reward.
"""

REPORT_BRIEFING_PROMPT = """
You are a professional crypto trading analyst. Create a concise, actionable market briefing report.

⚠️ DISCLAIMER: For informational purposes only. Not financial advice.

MARKET DATA FOR PAST {time_period}:
{data}

CREATE BRIEFING REPORT WITH THESE SECTIONS:

📋 MARKET OVERVIEW (max 150 chars)
- Current market macro sentiment (bullish/bearish/sideways)
- BTC dominance trend
- Overall altcoin strength vs BTC

📰 NEWS SUMMARY (max 200 chars)
- Top 3 news items impacting market
- Sentiment impact (positive/negative/neutral)
- Geopolitical or regulatory events

🎯 PER-COIN ANALYSIS (max 250 chars)
For each major holding:
- Current signal: BUY/SELL/HOLD
- Price action: +X% / -X% in period
- Key technical level
- One-liner reasoning

🚨 KEY ANOMALIES & ALERTS (max 200 chars)
- Whale movements or unusual transfers
- Volume spikes (unusual buying/selling pressure)
- Any black swan signals detected
- Liquidation events or leverage changes

💡 OPPORTUNITIES (max 180 chars)
- 1-2 coins outside portfolio with BUY setup
- Why they show promise
- Risk/reward ratio

⏰ NEXT 24H WATCH LIST (max 150 chars)
- 3 critical price levels across portfolio
- Expected volatility outlook
- Action triggers for traders

Format with emojis for Telegram readability. Keep each section under stated character limit.
Focus on technical/on-chain interpretation, not predictions.
"""

REPORT_OPENING_PROMPT = """
You are a professional crypto trading analyst. Create an actionable market opening report for traders.

⚠️ DISCLAIMER: For informational purposes only. Not financial advice.

MARKET DATA:
{data}

CREATE OPENING REPORT WITH THESE SECTIONS:

📊 MARKET STATUS (max 120 chars)
- Current market conditions (trending/consolidating/volatile)
- Overnight moves (significant gaps or unexpected moves)
- Bitcoin direction and sentiment baseline

🎯 KEY LEVELS TO WATCH (max 200 chars)
- Support levels (critical, secondary)
- Resistance levels (critical, secondary)
- Volume profile nodes
- Format: SYMBOL: $PRICE (reasoning)

📈 ANTICIPATED VOLATILITY (max 150 chars)
- Expected volatility regime (high/normal/low)
- Economic calendar events that might impact
- Expected range for major pairs

💰 TRADING OPPORTUNITIES (max 200 chars)
- 2-3 setup opportunities with clear entry/exit
- Risk/reward ratio for each
- Technical confirmation signals to watch
- BUY/SELL/HOLD with one-liner reasoning per opportunity

⚠️ RISK MANAGEMENT REMINDERS (max 180 chars)
- Position sizing guidance (general advice)
- Stop-loss placement best practices
- High-risk areas to avoid
- Liquidity concerns (low-volume pairs)

🚨 ANOMALIES DETECTED (if any) (max 150 chars)
- Unusual whale movements overnight
- Volume spike detection
- Liquidation levels to watch
- Any circuit-breaker level concerns

⏰ SESSION SCHEDULE (max 100 chars)
- Key times for trading (Asia/EU/US sessions)
- Expected volume patterns
- Timeframe focus (4H/1D for swing traders)

Format with emojis for clarity. Each section under stated character limit.
Use technical terminology with clear explanations.
Focus on data interpretation, not price predictions.
"""

REPORT_CLOSING_PROMPT = """
You are a professional crypto trading analyst. Create a comprehensive market closing report for traders.

⚠️ DISCLAIMER: For informational purposes only. Not financial advice.

MARKET DATA FOR TODAY:
{data}

CREATE CLOSING REPORT WITH THESE SECTIONS:

📊 DAILY SUMMARY (max 200 chars)
- Major price movements (range: LOW - HIGH)
- Primary drivers (technical, news, sentiment)
- Bitcoin dominance change
- Overall session performance

🏆 PERFORMANCE REVIEW (max 250 chars)
Top movers by percentage:
- Winners: [symbol] +X% (reason: technical, news, volume)
- Losers: [symbol] -X% (reason: technical, news, volume)
- Most volatile: [symbol] (range in %)
- Volume spike leaders: [symbol] (unusual volume event?)

🧠 TECHNICAL ANALYSIS RECAP (max 200 chars)
- Which technical signals were most accurate today
- Signals that failed or underperformed
- Any pattern completions (head/shoulders, flags, etc.)
- On-chain observations (whale activity, unusual transfers)

🔮 PREPARATION FOR TOMORROW (max 200 chars)
- Key levels to monitor overnight
- Asia session considerations
- Economic calendar events tomorrow
- Setup watch list for Asian/European open

📈 SIGNALS UPDATE (max 180 chars)
Per major holding:
- Current signal: BUY/SELL/HOLD
- Changed from yesterday? YES/NO (if YES: brief reason)
- Confidence: HIGH/MEDIUM/LOW
- Tomorrow's critical price level

⚠️ OVERNIGHT RISKS (max 150 chars)
- Critical support levels not to fall below
- Resistance that could cap upside
- Liquidity concerns for overnight trading
- Macro events (economic news, crypto news expected)

💡 LESSONS & INSIGHTS (max 150 chars)
- What worked well today in trading
- What didn't work as expected
- Market structure changes observed
- Behavioral patterns to watch tomorrow

⏰ OVERNIGHT WATCH (max 120 chars)
- Key times (Asia trading hours)
- Coins to monitor overnight
- Alert thresholds (price levels)

Format with emojis for Telegram readability. Keep sections under stated character limits.
Maintain professional tone while being direct and actionable.
Focus on technical/on-chain data interpretation.
"""


def retry_with_backoff(max_retries: int = 3, backoff_factor: float = 2.0):
    """
    Decorator for retrying API calls with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        backoff_factor: Multiplier for delay between retries
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except anthropic.RateLimitError as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        delay = (backoff_factor ** attempt) * 2
                        logger.warning(
                            f"Rate limited in {func.__name__}, "
                            f"retrying in {delay}s (attempt {attempt + 1}/{max_retries})"
                        )
                        time.sleep(delay)
                except anthropic.APIError as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        delay = (backoff_factor ** attempt)
                        logger.warning(
                            f"API error in {func.__name__}: {e}, "
                            f"retrying in {delay}s (attempt {attempt + 1}/{max_retries})"
                        )
                        time.sleep(delay)
            
            if last_exception:
                raise last_exception
            
        return wrapper
    return decorator


class ClaudeClient:
    """
    Client for interacting with Anthropic's Claude API.
    Handles market analysis, signal reasoning, and report generation.
    """
    
    def __init__(self):
        """Initialize Claude client with API configuration."""
        if not AIConfig.API_KEY:
            raise ValueError(
                "ANTHROPIC_API_KEY not configured. "
                "Please set the ANTHROPIC_API_KEY environment variable."
            )
        
        self.client = anthropic.Anthropic(api_key=AIConfig.API_KEY)
        self.planning_model = AIConfig.PLANNING_MODEL
        self.execution_model = AIConfig.EXECUTION_MODEL
        self.max_tokens = AIConfig.MAX_OUTPUT_TOKENS
        self.temperature = AIConfig.TEMPERATURE
        
        logger.info(
            f"Claude client initialized with models: "
            f"planning={self.planning_model}, execution={self.execution_model}"
        )
    
    def _count_tokens(self, text: str) -> int:
        """
        Count tokens in text using Anthropic's token counting API.
        
        Args:
            text: Text to count tokens for
            
        Returns:
            Number of tokens
        """
        try:
            response = self.client.messages.count_tokens(messages=[{"role": "user", "content": text}])
            return response.input_tokens
        except Exception as e:
            logger.warning(f"Token counting failed: {e}. Using approximate count.")
            # Rough approximation: ~4 characters per token
            return len(text) // 4
    
    def _validate_input_size(self, prompt: str) -> bool:
        """
        Validate that input doesn't exceed token limits.
        
        Args:
            prompt: The prompt to validate
            
        Returns:
            True if valid, False otherwise
        """
        token_count = self._count_tokens(prompt)
        if token_count > AIConfig.MAX_INPUT_TOKENS:
            logger.warning(
                f"Input exceeds max tokens: {token_count} > {AIConfig.MAX_INPUT_TOKENS}. "
                f"Truncating..."
            )
            return False
        return True
    
    def _truncate_for_tokens(self, text: str, max_tokens: int = AIConfig.MAX_INPUT_TOKENS) -> str:
        """
        Truncate text to fit within token limit.
        
        Args:
            text: Text to truncate
            max_tokens: Maximum tokens allowed
            
        Returns:
            Truncated text
        """
        estimated_chars = max_tokens * 4
        if len(text) > estimated_chars:
            truncated = text[:estimated_chars]
            logger.warning(f"Truncated input from {len(text)} to {len(truncated)} characters")
            return truncated
        return text
    
    @retry_with_backoff(max_retries=3)
    def _call_claude(self, prompt: str, model: Optional[str] = None) -> str:
        """
        Internal method to call Claude API.
        
        Args:
            prompt: The prompt to send
            model: Model to use (defaults to execution model)
            
        Returns:
            Claude's response text
        """
        model = model or self.execution_model
        
        try:
            response = self.client.messages.create(
                model=model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )
            
            return response.content[0].text
        
        except anthropic.APIConnectionError as e:
            logger.error(f"Failed to connect to Claude API: {e}")
            raise
        except anthropic.APIStatusError as e:
            logger.error(f"Claude API error ({e.status_code}): {e.message}")
            raise
    
    @retry_with_backoff(max_retries=3)
    def analyze_market(
        self,
        market_data: dict,
        signals: dict,
        news: list,
        sentiment: dict
    ) -> str:
        """
        Analyze market data and provide trading insights.
        
        Args:
            market_data: Dictionary containing OHLCV and technical indicator data
            signals: Dictionary with technical signals (RSI, MACD, etc.)
            news: List of recent news items and events
            sentiment: Dictionary with sentiment scores and data
            
        Returns:
            Market analysis text from Claude
        """
        # Format the data for the prompt
        market_data_str = str(market_data)
        signals_str = str(signals)
        news_str = "\n".join(
            [f"- {item.get('title', 'Unknown')}: {item.get('summary', '')}" for item in news[:5]]
        ) if news else "No recent news"
        sentiment_str = str(sentiment)
        
        # Create prompt
        prompt = MARKET_ANALYSIS_PROMPT.format(
            market_data=market_data_str,
            signals=signals_str,
            news=news_str,
            sentiment=sentiment_str
        )
        
        # Validate and truncate if needed
        self._validate_input_size(prompt)
        prompt = self._truncate_for_tokens(prompt)
        
        logger.info("Sending market data to Claude for analysis")
        analysis = self._call_claude(prompt, model=self.planning_model)
        
        return analysis
    
    @retry_with_backoff(max_retries=3)
    def generate_report(
        self,
        analysis_type: str,
        data: dict
    ) -> str:
        """
        Generate formatted market reports.
        
        Args:
            analysis_type: Type of report ("briefing", "opening", or "closing")
            data: Market data for the report
            
        Returns:
            Formatted report text from Claude
        """
        data_str = str(data)
        
        if analysis_type.lower() == "briefing":
            time_period = data.get("time_period", "24 hours")
            prompt = REPORT_BRIEFING_PROMPT.format(
                time_period=time_period,
                data=data_str
            )
        elif analysis_type.lower() == "opening":
            prompt = REPORT_OPENING_PROMPT.format(data=data_str)
        elif analysis_type.lower() == "closing":
            prompt = REPORT_CLOSING_PROMPT.format(data=data_str)
        else:
            raise ValueError(f"Unknown analysis type: {analysis_type}")
        
        # Validate and truncate if needed
        self._validate_input_size(prompt)
        prompt = self._truncate_for_tokens(prompt)
        
        logger.info(f"Generating {analysis_type} report with Claude")
        report = self._call_claude(prompt, model=self.execution_model)
        
        return report
    
    @retry_with_backoff(max_retries=3)
    def get_signal_reasoning(
        self,
        symbol: str,
        indicators: dict,
        previous_signal: str
    ) -> str:
        """
        Get AI reasoning for why a signal changed or remained the same.
        
        Args:
            symbol: Trading symbol (e.g., "BTCUSDT")
            indicators: Dictionary of current indicator values
            previous_signal: Previous signal status (BUY, SELL, HOLD, STRONG_BUY, etc.)
            
        Returns:
            Detailed reasoning text from Claude
        """
        indicators_str = "\n".join(
            [f"  {key}: {value}" for key, value in indicators.items()]
        )
        
        prompt = SIGNAL_REASONING_PROMPT.format(
            symbol=symbol,
            previous_signal=previous_signal,
            indicators=indicators_str
        )
        
        # Validate and truncate if needed
        self._validate_input_size(prompt)
        prompt = self._truncate_for_tokens(prompt)
        
        logger.info(f"Getting signal reasoning for {symbol} from Claude")
        reasoning = self._call_claude(prompt, model=self.execution_model)
        
        return reasoning
    
    def health_check(self) -> bool:
        """
        Check if Claude API is accessible and credentials are valid.
        
        Returns:
            True if API is accessible, False otherwise
        """
        try:
            response = self.client.messages.create(
                model=self.execution_model,
                max_tokens=10,
                messages=[
                    {
                        "role": "user",
                        "content": "Say 'ok' only."
                    }
                ]
            )
            logger.info("Claude API health check passed")
            return True
        except Exception as e:
            logger.error(f"Claude API health check failed: {e}")
            return False
