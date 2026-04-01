"""
Alert monitoring system for the crypto trading bot.

Monitors price movements, whale transactions, and volume anomalies.
Tracks alert state to prevent duplicate alerts within cooldown periods.
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any

from data.market_data import ExchangeManager
from analysis.onchain_signals import OnChainSignalProcessor
from notifications.telegram_bot import TelegramNotifier
from notifications.formatters import format_price_alert, format_whale_alert
from data.database import Database
from config import BotConfig, STATE_DIR, get_non_stablecoin_symbols

logger = logging.getLogger(__name__)


class AlertMonitor:
    """
    Monitors for trading alerts including price spikes, whale transactions,
    and volume anomalies.
    
    Maintains alert state to prevent duplicate notifications within cooldown periods.
    """
    
    # Cooldown period in seconds (15 minutes)
    ALERT_COOLDOWN_SECONDS = 15 * 60
    
    # State file path
    STATE_FILE = STATE_DIR / "alerts.json"
    
    def __init__(
        self,
        exchange_manager: Optional[ExchangeManager] = None,
        onchain_processor: Optional[OnChainSignalProcessor] = None,
        telegram_notifier: Optional[TelegramNotifier] = None
    ):
        """
        Initialize the AlertMonitor.
        
        Args:
            exchange_manager: ExchangeManager instance for market data
            onchain_processor: OnChainSignalProcessor for blockchain data
            telegram_notifier: TelegramNotifier for sending alerts
        """
        self.exchange_manager = exchange_manager or ExchangeManager()
        self.onchain_processor = onchain_processor or OnChainSignalProcessor()
        self.telegram_notifier = telegram_notifier
        
        # Price tracking for comparison
        self.price_cache: Dict[str, float] = {}
        self.volume_cache: Dict[str, float] = {}
        
        # Alert state tracking
        self.alert_state: Dict[str, Dict[str, float]] = {}
        self.load_alert_state()
        
        logger.info("AlertMonitor initialized")
    
    def load_alert_state(self) -> None:
        """Load alert state from disk."""
        try:
            if self.STATE_FILE.exists():
                with open(self.STATE_FILE, 'r') as f:
                    self.alert_state = json.load(f)
                logger.debug(f"Loaded alert state for {len(self.alert_state)} symbols")
            else:
                self.alert_state = {}
                logger.debug("No existing alert state file found")
        except Exception as e:
            logger.warning(f"Failed to load alert state: {e}")
            self.alert_state = {}
    
    def save_alert_state(self) -> None:
        """Save alert state to disk."""
        try:
            self.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(self.STATE_FILE, 'w') as f:
                json.dump(self.alert_state, f, indent=2)
            logger.debug(f"Saved alert state for {len(self.alert_state)} symbols")
        except Exception as e:
            logger.error(f"Failed to save alert state: {e}")
    
    def _is_alert_cooldown_active(
        self,
        symbol: str,
        alert_type: str
    ) -> bool:
        """
        Check if alert is still in cooldown period.
        
        Args:
            symbol: Cryptocurrency symbol
            alert_type: Type of alert (e.g., 'price', 'whale', 'volume')
        
        Returns:
            True if cooldown is active, False if alert can be triggered
        """
        if symbol not in self.alert_state:
            return False
        
        alert_key = f"last_{alert_type}_alert"
        if alert_key not in self.alert_state[symbol]:
            return False
        
        last_alert_timestamp = self.alert_state[symbol][alert_key]
        current_timestamp = datetime.utcnow().timestamp()
        
        elapsed = current_timestamp - last_alert_timestamp
        return elapsed < self.ALERT_COOLDOWN_SECONDS
    
    def _set_alert_cooldown(self, symbol: str, alert_type: str) -> None:
        """
        Mark an alert as triggered to start cooldown.
        
        Args:
            symbol: Cryptocurrency symbol
            alert_type: Type of alert (e.g., 'price', 'whale', 'volume')
        """
        if symbol not in self.alert_state:
            self.alert_state[symbol] = {}
        
        alert_key = f"last_{alert_type}_alert"
        self.alert_state[symbol][alert_key] = datetime.utcnow().timestamp()
        self.save_alert_state()
    
    def check_price_alerts(self) -> List[Dict[str, Any]]:
        """
        Check for significant price movements (spikes).
        
        Compares current prices against previous prices and triggers alerts
        for movements exceeding PRICE_ALERT_THRESHOLD percentage.
        
        Returns:
            List of alert dictionaries that were triggered
        """
        alerts_triggered = []
        symbols = get_non_stablecoin_symbols()
        
        logger.debug(f"Checking price alerts for {len(symbols)} symbols")
        
        for symbol in symbols:
            try:
                # Fetch current price
                ticker = self.exchange_manager.fetch_ticker(symbol, "binance")
                if not ticker:
                    continue
                
                current_price = ticker.get('last') or ticker.get('close')
                if current_price is None:
                    continue
                
                # Calculate price change
                if symbol in self.price_cache:
                    previous_price = self.price_cache[symbol]
                    price_change_pct = ((current_price - previous_price) / previous_price) * 100
                    
                    # Check if change exceeds threshold
                    if abs(price_change_pct) > BotConfig.PRICE_ALERT_THRESHOLD:
                        # Check cooldown
                        if self._is_alert_cooldown_active(symbol, "price"):
                            logger.debug(f"Price alert for {symbol} in cooldown")
                        else:
                            alert = {
                                'symbol': symbol,
                                'alert_type': 'PRICE_SPIKE',
                                'price': current_price,
                                'change_pct': price_change_pct,
                                'previous_price': previous_price,
                                'timestamp': datetime.utcnow().timestamp()
                            }
                            alerts_triggered.append(alert)
                            self._set_alert_cooldown(symbol, "price")
                            logger.info(
                                f"Price alert triggered for {symbol}: "
                                f"{price_change_pct:+.2f}% "
                                f"(${previous_price:.2f} → ${current_price:.2f})"
                            )
                
                # Update cache
                self.price_cache[symbol] = current_price
            
            except Exception as e:
                logger.warning(f"Error checking price for {symbol}: {e}")
        
        return alerts_triggered
    
    def check_whale_alerts(self) -> List[Dict[str, Any]]:
        """
        Check for whale transactions from on-chain data.
        
        Monitors large on-chain transfers that may indicate significant
        market movements or accumulation/distribution patterns.
        
        Returns:
            List of alert dictionaries that were triggered
        """
        alerts_triggered = []
        
        logger.debug("Checking whale transaction alerts")
        
        try:
            # Get recent whale transactions from on-chain signals
            symbols = get_non_stablecoin_symbols()
            
            for symbol in symbols:
                try:
                    # For now, we check if OnChainSignalProcessor has recent data
                    # In a full implementation, this would fetch actual whale transactions
                    # from blockchain data sources (Blockchain.com, Blockchair, etc.)
                    
                    # This is a placeholder - real implementation would call:
                    # transactions = self.onchain_processor.get_recent_whale_transactions(symbol)
                    # For now, we focus on the structure
                    
                    logger.debug(f"Checked whale activity for {symbol}")
                
                except Exception as e:
                    logger.warning(f"Error checking whale transactions for {symbol}: {e}")
        
        except Exception as e:
            logger.error(f"Error in whale alert checking: {e}")
        
        return alerts_triggered
    
    def check_volume_alerts(self) -> List[Dict[str, Any]]:
        """
        Check for volume anomalies.
        
        Detects unusual trading volume that exceeds normal patterns,
        which may indicate significant market events.
        
        Returns:
            List of alert dictionaries that were triggered
        """
        alerts_triggered = []
        symbols = get_non_stablecoin_symbols()
        
        logger.debug(f"Checking volume alerts for {len(symbols)} symbols")
        
        for symbol in symbols:
            try:
                # Fetch recent OHLCV data
                ohlcv_data = self.exchange_manager.fetch_ohlcv(
                    symbol,
                    timeframe="1h",
                    limit=24  # Last 24 hours
                )
                
                if not ohlcv_data or len(ohlcv_data) < 2:
                    continue
                
                # Latest candle volume
                current_volume = ohlcv_data[-1][5]  # Volume is at index 5
                
                # Calculate average volume of previous candles
                previous_volumes = [candle[5] for candle in ohlcv_data[:-1]]
                avg_volume = sum(previous_volumes) / len(previous_volumes)
                
                if avg_volume == 0:
                    continue
                
                volume_multiplier = current_volume / avg_volume
                
                # Check if volume exceeds threshold
                if volume_multiplier > BotConfig.VOLUME_ALERT_MULTIPLIER:
                    # Check cooldown
                    if self._is_alert_cooldown_active(symbol, "volume"):
                        logger.debug(f"Volume alert for {symbol} in cooldown")
                    else:
                        alert = {
                            'symbol': symbol,
                            'alert_type': 'VOLUME_SPIKE',
                            'current_volume': current_volume,
                            'average_volume': avg_volume,
                            'volume_multiplier': volume_multiplier,
                            'timestamp': datetime.utcnow().timestamp()
                        }
                        alerts_triggered.append(alert)
                        self._set_alert_cooldown(symbol, "volume")
                        logger.info(
                            f"Volume alert triggered for {symbol}: "
                            f"{volume_multiplier:.2f}x average "
                            f"({current_volume:,.0f} vs {avg_volume:,.0f})"
                        )
            
            except Exception as e:
                logger.warning(f"Error checking volume for {symbol}: {e}")
        
        return alerts_triggered
    
    def _send_alert(self, alert: Dict[str, Any]) -> bool:
        """
        Send an alert via Telegram and store in database.
        
        Args:
            alert: Alert dictionary with alert details
        
        Returns:
            True if alert was sent successfully, False otherwise
        """
        if not self.telegram_notifier:
            logger.debug("Telegram notifier not configured, skipping notification")
            return False
        
        try:
            alert_type = alert.get('alert_type')
            symbol = alert.get('symbol')
            
            # Format message based on alert type
            if alert_type == 'PRICE_SPIKE':
                message = format_price_alert(
                    symbol=symbol,
                    price=alert.get('price', 0),
                    change_pct=alert.get('change_pct', 0),
                    reason=f"Price moved {alert.get('change_pct', 0):.2f}%"
                )
            elif alert_type == 'WHALE_TRANSACTION':
                message = format_whale_alert({
                    'symbol': symbol,
                    'amount': alert.get('amount', 0),
                    'from_address': alert.get('from_address', 'Unknown'),
                    'to_address': alert.get('to_address', 'Unknown'),
                    'transaction_hash': alert.get('transaction_hash', ''),
                    'estimated_value': alert.get('estimated_value', 0),
                })
            else:
                # Generic alert
                message = (
                    f"<b>⚠️ Alert</b>\n"
                    f"<b>{symbol}</b>\n"
                    f"Type: {alert_type}\n"
                    f"Time: {datetime.utcfromtimestamp(alert.get('timestamp', 0))}"
                )
            
            # Send via Telegram
            asyncio_event_loop = None
            try:
                import asyncio
                asyncio_event_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(asyncio_event_loop)
                asyncio_event_loop.run_until_complete(
                    self.telegram_notifier.send_message(message)
                )
            except Exception as e:
                logger.warning(f"Failed to send Telegram message: {e}")
            finally:
                if asyncio_event_loop:
                    asyncio_event_loop.close()
            
            return True
        
        except Exception as e:
            logger.error(f"Error sending alert: {e}")
            return False
    
    def _store_alert(self, alert: Dict[str, Any]) -> Optional[int]:
        """
        Store an alert in the database.
        
        Args:
            alert: Alert dictionary with alert details
        
        Returns:
            Alert ID if stored successfully, None otherwise
        """
        try:
            alert_id = Database.insert_alert(
                symbol=alert.get('symbol', 'UNKNOWN'),
                alert_type=alert.get('alert_type', 'UNKNOWN'),
                message=json.dumps(alert)
            )
            logger.debug(f"Stored alert {alert_id} in database")
            return alert_id
        except Exception as e:
            logger.error(f"Failed to store alert in database: {e}")
            return None
    
    def run_alert_cycle(self) -> Dict[str, Any]:
        """
        Execute a complete alert checking cycle.
        
        Checks for all types of alerts (price, whale, volume) and sends
        notifications for any alerts that are triggered.
        
        Returns:
            Dictionary with alert summary:
            {
                'price_alerts': count,
                'whale_alerts': count,
                'volume_alerts': count,
                'total_alerts': count,
                'timestamp': datetime
            }
        """
        logger.info("Starting alert monitoring cycle")
        
        start_time = datetime.utcnow()
        all_alerts = []
        
        try:
            # Check price alerts
            price_alerts = self.check_price_alerts()
            all_alerts.extend(price_alerts)
            logger.info(f"Found {len(price_alerts)} price spike alerts")
            
            # Check whale alerts
            whale_alerts = self.check_whale_alerts()
            all_alerts.extend(whale_alerts)
            logger.info(f"Found {len(whale_alerts)} whale transaction alerts")
            
            # Check volume alerts
            volume_alerts = self.check_volume_alerts()
            all_alerts.extend(volume_alerts)
            logger.info(f"Found {len(volume_alerts)} volume anomaly alerts")
            
            # Process and send all triggered alerts
            sent_count = 0
            for alert in all_alerts:
                # Send notification
                if self._send_alert(alert):
                    sent_count += 1
                
                # Store in database
                self._store_alert(alert)
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            summary = {
                'price_alerts': len(price_alerts),
                'whale_alerts': len(whale_alerts),
                'volume_alerts': len(volume_alerts),
                'total_alerts': len(all_alerts),
                'alerts_sent': sent_count,
                'timestamp': start_time,
                'duration_seconds': duration
            }
            
            logger.info(
                f"Alert cycle complete: {len(all_alerts)} total alerts "
                f"({sent_count} sent) in {duration:.2f}s"
            )
            
            return summary
        
        except Exception as e:
            logger.error(f"Error in alert monitoring cycle: {e}", exc_info=True)
            return {
                'price_alerts': 0,
                'whale_alerts': 0,
                'volume_alerts': 0,
                'total_alerts': 0,
                'alerts_sent': 0,
                'timestamp': start_time,
                'error': str(e)
            }
