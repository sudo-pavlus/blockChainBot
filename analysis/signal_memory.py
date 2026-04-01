"""
Signal Memory System for Crypto Trading Bot.

Persists trading signals with reasoning, tracks previous signals,
and provides thread-safe access to signal history.
"""

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any
import threading
import logging

from config import STATE_DIR

logger = logging.getLogger(__name__)


class SignalMemory:
    """
    Manages persistent storage and retrieval of trading signals.
    
    Signals are stored in JSON format with timestamp and reasoning.
    Thread-safe with file locking for concurrent access.
    Automatically creates backups before overwrites.
    """
    
    def __init__(self, filename: str = "signals.json"):
        """
        Initialize SignalMemory with optional custom filename.
        
        Args:
            filename: Name of the JSON file in STATE_DIR (default: signals.json)
        """
        self.signals_file = STATE_DIR / filename
        self.backup_dir = STATE_DIR / "backups"
        self.lock = threading.RLock()
        
        # Ensure backup directory exists
        self.backup_dir.mkdir(exist_ok=True, parents=True)
        
        # Load or initialize signals
        self._signals: Dict[str, Dict[str, Any]] = self.load_signals()
    
    def load_signals(self) -> Dict[str, Dict[str, Any]]:
        """
        Load signals from JSON file.
        
        Returns:
            Dictionary of signals keyed by symbol, or empty dict if file doesn't exist.
        """
        with self.lock:
            if not self.signals_file.exists():
                logger.debug(f"Signals file not found at {self.signals_file}, starting fresh")
                return {}
            
            try:
                with open(self.signals_file, 'r') as f:
                    signals = json.load(f)
                logger.debug(f"Loaded {len(signals)} signals from {self.signals_file}")
                return signals
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Error loading signals from {self.signals_file}: {e}")
                return {}
    
    def save_signal(
        self,
        symbol: str,
        signal: str,
        reasoning: str = "",
        timestamp: Optional[str] = None
    ) -> bool:
        """
        Save or update a signal with reasoning and timestamp.
        
        Creates an automatic backup before saving.
        
        Args:
            symbol: Trading symbol (e.g., 'BTC', 'ETH')
            signal: Signal type (BUY, SELL, HOLD, etc.)
            reasoning: Explanation for the signal
            timestamp: Custom timestamp (auto-generated if not provided)
        
        Returns:
            True if save was successful, False otherwise
        """
        with self.lock:
            try:
                # Generate timestamp if not provided
                if timestamp is None:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                # Create backup if file exists
                if self.signals_file.exists():
                    self._create_backup()
                
                # Update in-memory signals
                self._signals[symbol] = {
                    "signal": signal,
                    "reasoning": reasoning,
                    "timestamp": timestamp
                }
                
                # Write to file
                with open(self.signals_file, 'w') as f:
                    json.dump(self._signals, f, indent=2)
                
                logger.debug(f"Saved signal for {symbol}: {signal}")
                return True
                
            except (IOError, OSError) as e:
                logger.error(f"Error saving signal for {symbol}: {e}")
                return False
    
    def get_previous_signal(self, symbol: str) -> Optional[Dict[str, str]]:
        """
        Retrieve the current (previous) signal for a symbol.
        
        Args:
            symbol: Trading symbol (e.g., 'BTC', 'ETH')
        
        Returns:
            Dictionary with 'signal', 'reasoning', 'timestamp' keys, or None if not found.
        """
        with self.lock:
            return self._signals.get(symbol)
    
    def has_signal_changed(self, symbol: str, new_signal: str) -> bool:
        """
        Check if a signal has changed from the previous one.
        
        Useful for detecting when a new signal differs from the stored one.
        
        Args:
            symbol: Trading symbol (e.g., 'BTC', 'ETH')
            new_signal: New signal to compare against
        
        Returns:
            True if signal has changed or no previous signal exists, False otherwise.
        """
        with self.lock:
            previous = self._signals.get(symbol)
            if previous is None:
                return True  # First signal for this symbol
            return previous.get("signal") != new_signal
    
    def get_all_signals(self) -> Dict[str, Dict[str, str]]:
        """
        Retrieve all current signals.
        
        Returns:
            Dictionary of all stored signals.
        """
        with self.lock:
            return self._signals.copy()
    
    def clear_old_signals(self, days: int = 30) -> int:
        """
        Remove signals older than specified number of days.
        
        Args:
            days: Number of days to retain (default: 30)
        
        Returns:
            Number of signals removed.
        """
        with self.lock:
            try:
                cutoff_date = datetime.now() - timedelta(days=days)
                removed_count = 0
                symbols_to_remove = []
                
                for symbol, data in self._signals.items():
                    try:
                        timestamp_str = data.get("timestamp", "")
                        signal_time = datetime.strptime(
                            timestamp_str, "%Y-%m-%d %H:%M:%S"
                        )
                        
                        if signal_time < cutoff_date:
                            symbols_to_remove.append(symbol)
                            removed_count += 1
                    except ValueError:
                        # Skip signals with invalid timestamp format
                        pass
                
                # Remove old signals
                for symbol in symbols_to_remove:
                    del self._signals[symbol]
                    logger.debug(f"Removed old signal for {symbol}")
                
                # Save updated signals
                if removed_count > 0:
                    with open(self.signals_file, 'w') as f:
                        json.dump(self._signals, f, indent=2)
                    logger.info(f"Cleared {removed_count} signals older than {days} days")
                
                return removed_count
                
            except Exception as e:
                logger.error(f"Error clearing old signals: {e}")
                return 0
    
    def _create_backup(self) -> bool:
        """
        Create a timestamped backup of the current signals file.
        
        Returns:
            True if backup was successful, False otherwise.
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = self.backup_dir / f"signals_backup_{timestamp}.json"
            shutil.copy2(self.signals_file, backup_file)
            logger.debug(f"Created backup: {backup_file}")
            return True
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return False
    
    def get_signal_history(self, symbol: str) -> Optional[Dict[str, str]]:
        """
        Get the most recent signal for a symbol.
        
        Alias for get_previous_signal for semantic clarity.
        
        Args:
            symbol: Trading symbol
        
        Returns:
            Signal dictionary or None
        """
        return self.get_previous_signal(symbol)
    
    def signal_exists(self, symbol: str) -> bool:
        """
        Check if a signal exists for a symbol.
        
        Args:
            symbol: Trading symbol
        
        Returns:
            True if signal exists, False otherwise
        """
        with self.lock:
            return symbol in self._signals
    
    def get_signal_count(self) -> int:
        """
        Get total number of stored signals.
        
        Returns:
            Number of signals in memory
        """
        with self.lock:
            return len(self._signals)
