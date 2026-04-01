"""
Message formatters for crypto trading bot notifications.
Provides HTML-formatted messages with emojis for Telegram compatibility.
"""

from datetime import datetime
from typing import Dict, List, Optional


def _format_timestamp() -> str:
    """Get current timestamp in HH:MM:SS format."""
    return datetime.now().strftime("%H:%M:%S")


def _format_percentage(value: float) -> str:
    """Format percentage with color indicator."""
    if value > 0:
        return f"<b><span class='positive'>+{value:.2f}%</span></b>"
    elif value < 0:
        return f"<b><span class='negative'>{value:.2f}%</span></b>"
    return f"<b>{value:.2f}%</b>"


def format_market_briefing(data: Dict) -> str:
    """
    Format market briefing with top gainers/losers and portfolio overview.
    
    Args:
        data: Dict with keys:
            - top_gainers: list of (symbol, price, change_pct) tuples
            - top_losers: list of (symbol, price, change_pct) tuples
            - portfolio_prices: dict of {symbol: current_price}
            - timestamp: optional timestamp string
    
    Returns:
        HTML formatted message string
    """
    timestamp = _format_timestamp()
    
    message = f"<b>📊 Market Briefing</b> <code>[{timestamp}]</code>\n"
    message += "━" * 40 + "\n\n"
    
    # Top Gainers
    top_gainers = data.get("top_gainers", [])
    if top_gainers:
        message += "<b>🟢 Top Gainers:</b>\n"
        for symbol, price, change_pct in top_gainers[:3]:
            emoji = "🚀" if change_pct > 10 else "📈"
            message += f"{emoji} <b>{symbol}</b>: ${price:.2f} <i>(+{change_pct:.2f}%)</i>\n"
        message += "\n"
    
    # Top Losers
    top_losers = data.get("top_losers", [])
    if top_losers:
        message += "<b>🔴 Top Losers:</b>\n"
        for symbol, price, change_pct in top_losers[:3]:
            emoji = "💥" if change_pct < -10 else "📉"
            message += f"{emoji} <b>{symbol}</b>: ${price:.2f} <i>({change_pct:.2f}%)</i>\n"
        message += "\n"
    
    # Portfolio Overview
    portfolio_prices = data.get("portfolio_prices", {})
    if portfolio_prices:
        message += "<b>💰 Portfolio Overview:</b>\n"
        for symbol, price in list(portfolio_prices.items())[:5]:
            message += f"• <b>{symbol}</b>: ${price:.2f}\n"
    
    return message


def format_opening_report(news: List[Dict], portfolio: Dict, sentiment: Dict) -> str:
    """
    Format morning opening report with overnight news and market sentiment.
    
    Args:
        news: List of news items with keys: title, source, sentiment
        portfolio: Dict with portfolio holdings and performance
        sentiment: Dict with market sentiment metrics
    
    Returns:
        HTML formatted message string
    """
    timestamp = _format_timestamp()
    
    message = f"<b>☀️ Opening Report</b> <code>[{timestamp}]</code>\n"
    message += "━" * 40 + "\n\n"
    
    # Market Sentiment
    if sentiment:
        fear_greed = sentiment.get("fear_greed_index", 50)
        sentiment_label = "📈 Bullish" if fear_greed > 60 else "📉 Bearish" if fear_greed < 40 else "➡️ Neutral"
        message += f"<b>Sentiment:</b> {sentiment_label} (FGI: {fear_greed})\n"
        message += f"<b>Trend:</b> {sentiment.get('trend', 'Unknown')}\n\n"
    
    # Overnight News
    if news:
        message += "<b>📰 Overnight News:</b>\n"
        for item in news[:3]:
            title = item.get("title", "Unknown")
            source = item.get("source", "Unknown")
            item_sentiment = item.get("sentiment", "neutral")
            emoji = "📢" if item_sentiment == "positive" else "⚠️" if item_sentiment == "negative" else "ℹ️"
            message += f"{emoji} {title}\n   <i>({source})</i>\n"
        message += "\n"
    
    # Portfolio Status
    if portfolio:
        total_value = portfolio.get("total_value", 0)
        daily_change = portfolio.get("daily_change_pct", 0)
        change_emoji = "🟢" if daily_change >= 0 else "🔴"
        message += f"<b>Portfolio:</b>\n"
        message += f"{change_emoji} <b>Total Value:</b> ${total_value:,.2f}\n"
        message += f"{change_emoji} <b>Daily Change:</b> {daily_change:+.2f}%\n"
    
    message += "\n<i>Ready for trading day ahead</i>"
    return message


def format_closing_report(day_summary: Dict, risk_analysis: Dict) -> str:
    """
    Format end-of-day closing report with performance and risk metrics.
    
    Args:
        day_summary: Dict with daily stats:
            - total_trades: number of trades
            - winning_trades: count
            - losing_trades: count
            - daily_pnl: profit/loss
            - daily_return_pct: percentage return
        risk_analysis: Dict with risk metrics:
            - max_drawdown: maximum drawdown percentage
            - sharpe_ratio: risk-adjusted return
            - portfolio_volatility: volatility percentage
            - risk_level: 'low', 'medium', 'high'
    
    Returns:
        HTML formatted message string
    """
    timestamp = _format_timestamp()
    
    message = f"<b>🌙 Closing Report</b> <code>[{timestamp}]</code>\n"
    message += "━" * 40 + "\n\n"
    
    # Daily Performance
    if day_summary:
        total_trades = day_summary.get("total_trades", 0)
        winning = day_summary.get("winning_trades", 0)
        losing = day_summary.get("losing_trades", 0)
        daily_pnl = day_summary.get("daily_pnl", 0)
        daily_return = day_summary.get("daily_return_pct", 0)
        
        win_rate = (winning / total_trades * 100) if total_trades > 0 else 0
        pnl_emoji = "🟢" if daily_pnl >= 0 else "🔴"
        
        message += "<b>📈 Daily Performance:</b>\n"
        message += f"• <b>Trades:</b> {total_trades} ({winning}W / {losing}L) - Win Rate: {win_rate:.1f}%\n"
        message += f"{pnl_emoji} <b>P&L:</b> ${daily_pnl:+,.2f} ({daily_return:+.2f}%)\n\n"
    
    # Risk Analysis
    if risk_analysis:
        max_dd = risk_analysis.get("max_drawdown", 0)
        volatility = risk_analysis.get("portfolio_volatility", 0)
        sharpe = risk_analysis.get("sharpe_ratio", 0)
        risk_level = risk_analysis.get("risk_level", "unknown").upper()
        
        risk_emoji = "🟢" if risk_level == "LOW" else "🟡" if risk_level == "MEDIUM" else "🔴"
        
        message += "<b>⚠️ Risk Metrics:</b>\n"
        message += f"{risk_emoji} <b>Risk Level:</b> {risk_level}\n"
        message += f"• <b>Max Drawdown:</b> {max_dd:.2f}%\n"
        message += f"• <b>Volatility:</b> {volatility:.2f}%\n"
        message += f"• <b>Sharpe Ratio:</b> {sharpe:.2f}\n"
    
    message += "\n<i>See you tomorrow!</i>"
    return message


def format_price_alert(symbol: str, price: float, change_pct: float, reason: str) -> str:
    """
    Format significant price movement alert.
    
    Args:
        symbol: Cryptocurrency symbol (e.g., 'BTC', 'ETH')
        price: Current price
        change_pct: Percentage change
        reason: Reason for the alert
    
    Returns:
        HTML formatted message string
    """
    timestamp = _format_timestamp()
    
    # Determine severity
    abs_change = abs(change_pct)
    if abs_change > 15:
        emoji = "🚨" if change_pct < 0 else "🚀"
        severity = "CRITICAL"
    elif abs_change > 10:
        emoji = "⚠️" if change_pct < 0 else "📈"
        severity = "HIGH"
    else:
        emoji = "📢" if change_pct < 0 else "📊"
        severity = "MEDIUM"
    
    message = f"{emoji} <b>Price Alert [{severity}]</b> <code>[{timestamp}]</code>\n"
    message += "━" * 40 + "\n"
    message += f"<b>{symbol}</b>\n"
    message += f"💵 <b>Price:</b> ${price:,.2f}\n"
    message += f"📊 <b>Change:</b> {change_pct:+.2f}%\n"
    message += f"💡 <b>Reason:</b> {reason}\n"
    message += f"\n<i>Monitor closely for trading opportunities</i>"
    
    return message


def format_whale_alert(transaction: Dict) -> str:
    """
    Format large on-chain transfer alert.
    
    Args:
        transaction: Dict with keys:
            - symbol: cryptocurrency symbol
            - amount: amount transferred
            - from_address: sender address (or exchange name)
            - to_address: recipient address (or exchange name)
            - transaction_hash: tx hash
            - timestamp: transaction time
            - estimated_value: USD value
    
    Returns:
        HTML formatted message string
    """
    current_time = _format_timestamp()
    
    symbol = transaction.get("symbol", "Unknown")
    amount = transaction.get("amount", 0)
    from_addr = transaction.get("from_address", "Unknown")
    to_addr = transaction.get("to_address", "Unknown")
    tx_hash = transaction.get("transaction_hash", "")
    value = transaction.get("estimated_value", 0)
    
    # Shorten addresses for readability
    def shorten_addr(addr: str, max_len: int = 10) -> str:
        if len(addr) <= max_len:
            return addr
        return addr[:max_len // 2] + "..." + addr[-max_len // 2:]
    
    message = f"<b>🐋 Whale Alert!</b> <code>[{current_time}]</code>\n"
    message += "━" * 40 + "\n"
    message += f"<b>{symbol}</b>\n"
    message += f"🔄 <b>Amount:</b> {amount:,.0f} {symbol}\n"
    message += f"💰 <b>Value:</b> ${value:,.0f}\n"
    message += f"\n📤 <b>From:</b> <code>{shorten_addr(from_addr)}</code>\n"
    message += f"📥 <b>To:</b> <code>{shorten_addr(to_addr)}</code>\n"
    
    if tx_hash:
        message += f"🔗 <b>TX:</b> <code>{shorten_addr(tx_hash)}</code>\n"
    
    message += f"\n<i>Large movement detected - Market impact possible</i>"
    
    return message


def format_signal_change(symbol: str, old_signal: str, new_signal: str, reasoning: str) -> str:
    """
    Format trading signal change notification.
    
    Args:
        symbol: Cryptocurrency symbol
        old_signal: Previous signal (e.g., 'BUY', 'SELL', 'HOLD')
        new_signal: New signal
        reasoning: Explanation for the change
    
    Returns:
        HTML formatted message string
    """
    timestamp = _format_timestamp()
    
    # Determine emoji based on signal change
    signal_emojis = {
        "BUY": "🟢",
        "SELL": "🔴",
        "HOLD": "➡️",
        "CLOSE": "⛔"
    }
    
    old_emoji = signal_emojis.get(old_signal, "❓")
    new_emoji = signal_emojis.get(new_signal, "❓")
    
    # Determine if change is bullish or bearish
    bullish_changes = [
        ("SELL", "BUY"),
        ("HOLD", "BUY"),
        ("CLOSE", "BUY")
    ]
    bearish_changes = [
        ("BUY", "SELL"),
        ("BUY", "HOLD"),
        ("HOLD", "SELL")
    ]
    
    change_type = "bullish" if (old_signal, new_signal) in bullish_changes else \
                  "bearish" if (old_signal, new_signal) in bearish_changes else \
                  "neutral"
    
    change_emoji = "🟢" if change_type == "bullish" else "🔴" if change_type == "bearish" else "🟡"
    
    message = f"{change_emoji} <b>Signal Change</b> <code>[{timestamp}]</code>\n"
    message += "━" * 40 + "\n"
    message += f"<b>{symbol}</b>\n\n"
    message += f"{old_emoji} <b>{old_signal}</b> → {new_emoji} <b>{new_signal}</b>\n\n"
    message += f"<b>📋 Analysis:</b>\n"
    message += f"<i>{reasoning}</i>\n\n"
    message += f"<b>Action:</b> Review your positions"
    
    return message
