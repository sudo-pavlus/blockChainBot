"""Telegram bot for sending notifications and alerts to the user."""

import asyncio
import time
from typing import Optional, Dict, Any, List
from datetime import datetime

from telegram import Bot
from telegram.error import TelegramError

from config import TelegramConfig


class RateLimiter:
    """Rate limiter for Telegram messages (max 30 messages/second per chat)."""

    def __init__(self, max_messages: int = 30, time_window: float = 1.0):
        """
        Initialize rate limiter.

        Args:
            max_messages: Maximum number of messages allowed in time window
            time_window: Time window in seconds
        """
        self.max_messages = max_messages
        self.time_window = time_window
        self.messages: List[float] = []
        self.lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Wait if rate limit would be exceeded."""
        async with self.lock:
            now = time.time()
            # Remove old messages outside the time window
            self.messages = [msg_time for msg_time in self.messages 
                           if now - msg_time < self.time_window]
            
            # If at limit, wait
            if len(self.messages) >= self.max_messages:
                sleep_time = self.time_window - (now - self.messages[0])
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
            
            self.messages.append(time.time())


class TelegramNotifier:
    """Send notifications and alerts via Telegram."""

    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        """
        Initialize Telegram notifier.

        Args:
            bot_token: Telegram bot token (defaults to TelegramConfig.BOT_TOKEN)
            chat_id: Target chat ID (defaults to TelegramConfig.CHAT_ID)
        """
        self.bot_token = bot_token or TelegramConfig.BOT_TOKEN
        self.chat_id = chat_id or TelegramConfig.CHAT_ID
        
        if not self.bot_token or not self.chat_id:
            raise ValueError(
                "Telegram bot token and chat ID are required. "
                "Set via constructor or TelegramConfig."
            )
        
        self.bot = Bot(token=self.bot_token)
        self.rate_limiter = RateLimiter(max_messages=30, time_window=1.0)

    def split_long_message(self, text: str, max_length: int = 4096) -> List[str]:
        """
        Split message if it exceeds Telegram's character limit.

        Args:
            text: Message text
            max_length: Maximum characters per message (Telegram limit is 4096)

        Returns:
            List of message chunks
        """
        if len(text) <= max_length:
            return [text]
        
        chunks = []
        current_chunk = ""
        
        # Try to split by lines first
        lines = text.split("\n")
        for line in lines:
            if len(current_chunk) + len(line) + 1 <= max_length:
                current_chunk += line + "\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.rstrip())
                current_chunk = line + "\n"
        
        if current_chunk:
            chunks.append(current_chunk.rstrip())
        
        return chunks

    @staticmethod
    def format_price_change(symbol: str, price: float, change_pct: float) -> str:
        """
        Format price change with emoji.

        Args:
            symbol: Trading pair symbol (e.g., "BTC/USDT")
            price: Current price
            change_pct: Percentage change

        Returns:
            Formatted price change string
        """
        emoji = "🟢" if change_pct >= 0 else "🔴"
        sign = "+" if change_pct >= 0 else ""
        return (
            f"{emoji} <b>{symbol}</b>\n"
            f"Price: ${price:,.2f}\n"
            f"Change: {sign}{change_pct:.2f}%"
        )

    @staticmethod
    def format_signal(symbol: str, signal: str, reasoning: str) -> str:
        """
        Format trading signal with emoji.

        Args:
            symbol: Trading pair symbol
            signal: Signal type (BUY, SELL, HOLD)
            reasoning: Reason for the signal

        Returns:
            Formatted signal string
        """
        signal_emoji = {
            "BUY": "🟢 BUY",
            "SELL": "🔴 SELL",
            "HOLD": "🟡 HOLD",
        }.get(signal.upper(), signal)
        
        return (
            f"<b>Signal for {symbol}</b>\n"
            f"{signal_emoji}\n\n"
            f"<i>Reasoning:</i>\n{reasoning}"
        )

    async def send_message(
        self, 
        text: str, 
        parse_mode: str = "HTML"
    ) -> bool:
        """
        Send a single message to the chat.

        Args:
            text: Message text
            parse_mode: Parse mode for formatting (HTML, Markdown, or None)

        Returns:
            True if successful, False otherwise
        """
        try:
            await self.rate_limiter.acquire()
            
            chunks = self.split_long_message(text)
            for chunk in chunks:
                try:
                    await self.bot.send_message(
                        chat_id=self.chat_id,
                        text=chunk,
                        parse_mode=parse_mode
                    )
                except TelegramError as e:
                    if "message text is empty" in str(e).lower():
                        continue
                    raise
            
            return True
        
        except TelegramError as e:
            print(f"Telegram error sending message: {e}")
            return False
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"Unexpected error sending message: {e}")
            return False

    async def send_alert(
        self, 
        alert_type: str, 
        symbol: str, 
        message: str
    ) -> bool:
        """
        Send a formatted alert.

        Args:
            alert_type: Type of alert (PRICE, VOLUME, TECHNICAL, etc.)
            symbol: Trading pair symbol
            message: Alert message content

        Returns:
            True if successful, False otherwise
        """
        alert_emoji = {
            "PRICE": "💰",
            "VOLUME": "📊",
            "TECHNICAL": "📈",
            "RISK": "⚠️",
            "INFO": "ℹ️",
        }.get(alert_type.upper(), "🔔")
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        formatted_alert = (
            f"{alert_emoji} <b>{alert_type} Alert</b>\n"
            f"<b>Symbol:</b> {symbol}\n"
            f"<b>Time:</b> {timestamp}\n\n"
            f"{message}"
        )
        
        return await self.send_message(formatted_alert, parse_mode="HTML")

    async def send_briefing(self, briefing_data: Dict[str, Any]) -> bool:
        """
        Send a formatted market briefing.

        Args:
            briefing_data: Dictionary containing briefing information with keys:
                - title: Briefing title
                - timestamp: Briefing timestamp
                - top_gainers: List of top gaining symbols
                - top_losers: List of top losing symbols
                - market_summary: Overall market summary
                - key_levels: Important support/resistance levels

        Returns:
            True if successful, False otherwise
        """
        title = briefing_data.get("title", "Market Briefing")
        timestamp = briefing_data.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        
        briefing_text = f"📊 <b>{title}</b>\n"
        briefing_text += f"<i>{timestamp}</i>\n\n"
        
        # Top gainers
        if briefing_data.get("top_gainers"):
            briefing_text += "<b>🟢 Top Gainers:</b>\n"
            for item in briefing_data["top_gainers"][:5]:
                briefing_text += f"  • {item}\n"
            briefing_text += "\n"
        
        # Top losers
        if briefing_data.get("top_losers"):
            briefing_text += "<b>🔴 Top Losers:</b>\n"
            for item in briefing_data["top_losers"][:5]:
                briefing_text += f"  • {item}\n"
            briefing_text += "\n"
        
        # Market summary
        if briefing_data.get("market_summary"):
            briefing_text += f"<b>Summary:</b> {briefing_data['market_summary']}\n\n"
        
        # Key levels
        if briefing_data.get("key_levels"):
            briefing_text += "<b>Key Levels:</b>\n"
            briefing_text += briefing_data["key_levels"]
        
        return await self.send_message(briefing_text, parse_mode="HTML")

    async def send_report(
        self, 
        report_type: str, 
        content: str
    ) -> bool:
        """
        Send an analysis report.

        Args:
            report_type: Type of report (DAILY, WEEKLY, TECHNICAL_ANALYSIS, etc.)
            content: Report content

        Returns:
            True if successful, False otherwise
        """
        report_emoji = {
            "DAILY": "📅",
            "WEEKLY": "📆",
            "TECHNICAL_ANALYSIS": "🔬",
            "PERFORMANCE": "📊",
            "SUMMARY": "📝",
        }.get(report_type.upper(), "📄")
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        formatted_report = (
            f"{report_emoji} <b>{report_type} Report</b>\n"
            f"<i>{timestamp}</i>\n\n"
            f"{content}"
        )
        
        return await self.send_message(formatted_report, parse_mode="HTML")

    async def send_error(self, error_message: str) -> bool:
        """
        Send an error notification.

        Args:
            error_message: Error message content

        Returns:
            True if successful, False otherwise
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        formatted_error = (
            f"❌ <b>Error Notification</b>\n"
            f"<i>{timestamp}</i>\n\n"
            f"{error_message}"
        )
        
        return await self.send_message(formatted_error, parse_mode="HTML")

    async def close(self) -> None:
        """Close the bot connection."""
        await self.bot.session.close()

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
