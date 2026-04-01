"""
SQLite database layer for the Crypto Trading Bot.
Handles connection management, schema creation, and data operations.
"""

import sqlite3
import json
import logging
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

from config.settings import DatabaseConfig

logger = logging.getLogger(__name__)


class DatabaseConnection:
    """Context manager for SQLite database connections."""
    
    def __init__(self, db_path: Path):
        """Initialize database connection manager."""
        self.db_path = db_path
        self.connection: Optional[sqlite3.Connection] = None
    
    def __enter__(self) -> sqlite3.Connection:
        """Open database connection."""
        try:
            self.connection = sqlite3.connect(
                str(self.db_path),
                timeout=DatabaseConfig.TIMEOUT_SECONDS,
                check_same_thread=False
            )
            # Enable foreign keys
            self.connection.execute("PRAGMA foreign_keys = ON")
            # Return rows as dictionaries
            self.connection.row_factory = sqlite3.Row
            return self.connection
        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Close database connection."""
        if self.connection:
            if exc_type is None:
                self.connection.commit()
            else:
                self.connection.rollback()
            self.connection.close()


@contextmanager
def get_connection():
    """Context manager for database connections."""
    db_path = DatabaseConfig.PATH
    db_conn = DatabaseConnection(db_path)
    try:
        with db_conn as conn:
            yield conn
    except Exception as e:
        logger.error(f"Database operation failed: {e}")
        raise


class Database:
    """Main database interface class."""
    
    @staticmethod
    def init_db() -> None:
        """Initialize database schema if not already created."""
        logger.info("Initializing database schema...")
        
        with get_connection() as conn:
            cursor = conn.cursor()
            
            # Create candles table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS candles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    timestamp INTEGER NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, exchange, timeframe, timestamp)
                )
            """)
            logger.debug("Created candles table")
            
            # Create indices for candles table
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_candles_symbol 
                ON candles(symbol)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_candles_timeframe 
                ON candles(timeframe)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_candles_timestamp 
                ON candles(timestamp DESC)
            """)
            logger.debug("Created candles indices")
            
            # Create signals table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    timestamp INTEGER NOT NULL,
                    signal TEXT NOT NULL CHECK(signal IN ('BUY', 'SELL', 'HOLD')),
                    score INTEGER NOT NULL,
                    reasoning TEXT,
                    indicators TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, timestamp)
                )
            """)
            logger.debug("Created signals table")
            
            # Create indices for signals table
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_signals_symbol 
                ON signals(symbol)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_signals_timestamp 
                ON signals(timestamp DESC)
            """)
            logger.debug("Created signals indices")
            
            # Create alerts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    alert_type TEXT NOT NULL,
                    triggered_at INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            logger.debug("Created alerts table")
            
            # Create indices for alerts table
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_alerts_symbol 
                ON alerts(symbol)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_alerts_triggered_at 
                ON alerts(triggered_at DESC)
            """)
            logger.debug("Created alerts indices")
            
            conn.commit()
            logger.info("Database schema initialized successfully")
    
    @staticmethod
    def insert_candles(candles: List[Dict[str, Any]]) -> int:
        """
        Bulk insert candles into the database.
        
        Args:
            candles: List of candle dictionaries with keys:
                    symbol, exchange, timeframe, timestamp, open, high, low, close, volume
        
        Returns:
            Number of candles inserted (ignores duplicates)
        """
        if not candles:
            return 0
        
        with get_connection() as conn:
            cursor = conn.cursor()
            
            inserted_count = 0
            for candle in candles:
                try:
                    cursor.execute("""
                        INSERT OR IGNORE INTO candles
                        (symbol, exchange, timeframe, timestamp, open, high, low, close, volume)
                        VALUES (:symbol, :exchange, :timeframe, :timestamp, :open, :high, :low, :close, :volume)
                    """, candle)
                    inserted_count += cursor.rowcount
                except sqlite3.Error as e:
                    logger.warning(f"Failed to insert candle {candle}: {e}")
            
            conn.commit()
            logger.debug(f"Inserted {inserted_count} candles")
            return inserted_count
    
    @staticmethod
    def get_candles(
        symbol: str,
        timeframe: str,
        limit: int = 100,
        exchange: str = "binance"
    ) -> List[Dict[str, Any]]:
        """
        Fetch recent candles from the database.
        
        Args:
            symbol: Trading symbol (e.g., 'BTCUSD')
            timeframe: Timeframe (e.g., '1h', '4h', '1d')
            limit: Maximum number of candles to return
            exchange: Exchange name (default: 'binance')
        
        Returns:
            List of candle dictionaries ordered by timestamp descending
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, symbol, exchange, timeframe, timestamp, open, high, low, close, volume, created_at
                FROM candles
                WHERE symbol = ? AND exchange = ? AND timeframe = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (symbol, exchange, timeframe, limit))
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    @staticmethod
    def insert_signal(
        symbol: str,
        signal: str,
        score: int,
        reasoning: Optional[str] = None,
        indicators: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Insert a trading signal into the database.
        
        Args:
            symbol: Trading symbol
            signal: Signal type ('BUY', 'SELL', 'HOLD')
            score: Signal score
            reasoning: Explanation for the signal
            indicators: Dictionary of indicator values (will be JSON serialized)
        
        Returns:
            ID of inserted signal
        """
        if signal not in ('BUY', 'SELL', 'HOLD'):
            raise ValueError(f"Invalid signal type: {signal}")
        
        with get_connection() as conn:
            cursor = conn.cursor()
            
            timestamp = int(datetime.utcnow().timestamp())
            indicators_json = json.dumps(indicators) if indicators else None
            
            try:
                cursor.execute("""
                    INSERT INTO signals (symbol, timestamp, signal, score, reasoning, indicators)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (symbol, timestamp, signal, score, reasoning, indicators_json))
                
                signal_id = cursor.lastrowid
                conn.commit()
                logger.debug(f"Inserted signal {signal_id} for {symbol}: {signal}")
                return signal_id
            except sqlite3.IntegrityError as e:
                logger.warning(f"Signal already exists for {symbol} at {timestamp}: {e}")
                raise
    
    @staticmethod
    def get_latest_signal(symbol: str) -> Optional[Dict[str, Any]]:
        """
        Fetch the most recent signal for a symbol.
        
        Args:
            symbol: Trading symbol
        
        Returns:
            Signal dictionary or None if no signals exist
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, symbol, timestamp, signal, score, reasoning, indicators, created_at
                FROM signals
                WHERE symbol = ?
                ORDER BY timestamp DESC
                LIMIT 1
            """, (symbol,))
            
            row = cursor.fetchone()
            if row:
                signal_dict = dict(row)
                # Parse JSON indicators if present
                if signal_dict.get('indicators'):
                    signal_dict['indicators'] = json.loads(signal_dict['indicators'])
                return signal_dict
            return None
    
    @staticmethod
    def get_signals(
        symbol: str,
        limit: int = 100,
        days: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch signals for a symbol.
        
        Args:
            symbol: Trading symbol
            limit: Maximum number of signals to return
            days: Limit results to last N days (None = no limit)
        
        Returns:
            List of signal dictionaries ordered by timestamp descending
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            
            if days:
                cutoff_timestamp = int((datetime.utcnow() - timedelta(days=days)).timestamp())
                cursor.execute("""
                    SELECT id, symbol, timestamp, signal, score, reasoning, indicators, created_at
                    FROM signals
                    WHERE symbol = ? AND timestamp >= ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                """, (symbol, cutoff_timestamp, limit))
            else:
                cursor.execute("""
                    SELECT id, symbol, timestamp, signal, score, reasoning, indicators, created_at
                    FROM signals
                    WHERE symbol = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                """, (symbol, limit))
            
            rows = cursor.fetchall()
            signals = []
            for row in rows:
                signal_dict = dict(row)
                if signal_dict.get('indicators'):
                    signal_dict['indicators'] = json.loads(signal_dict['indicators'])
                signals.append(signal_dict)
            return signals
    
    @staticmethod
    def insert_alert(
        symbol: str,
        alert_type: str,
        message: str
    ) -> int:
        """
        Insert an alert into the database.
        
        Args:
            symbol: Trading symbol
            alert_type: Type of alert (e.g., 'PRICE_SPIKE', 'VOLUME_SPIKE', 'SIGNAL')
            message: Alert message
        
        Returns:
            ID of inserted alert
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            
            triggered_at = int(datetime.utcnow().timestamp())
            
            cursor.execute("""
                INSERT INTO alerts (symbol, alert_type, triggered_at, message)
                VALUES (?, ?, ?, ?)
            """, (symbol, alert_type, triggered_at, message))
            
            alert_id = cursor.lastrowid
            conn.commit()
            logger.debug(f"Inserted alert {alert_id} for {symbol}: {alert_type}")
            return alert_id
    
    @staticmethod
    def get_alerts(
        symbol: Optional[str] = None,
        limit: int = 100,
        alert_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch alerts from the database.
        
        Args:
            symbol: Filter by symbol (None = all symbols)
            limit: Maximum number of alerts to return
            alert_type: Filter by alert type (None = all types)
        
        Returns:
            List of alert dictionaries ordered by triggered_at descending
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            
            query = "SELECT id, symbol, alert_type, triggered_at, message, created_at FROM alerts WHERE 1=1"
            params = []
            
            if symbol:
                query += " AND symbol = ?"
                params.append(symbol)
            
            if alert_type:
                query += " AND alert_type = ?"
                params.append(alert_type)
            
            query += " ORDER BY triggered_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    @staticmethod
    def cleanup_old_data() -> Dict[str, int]:
        """
        Remove data older than the retention periods specified in config.
        
        Returns:
            Dictionary with cleanup statistics:
            {
                'candles_deleted': int,
                'signals_deleted': int,
                'alerts_deleted': int
            }
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            stats = {}
            
            # Clean old candles
            cutoff_timestamp = int(
                (datetime.utcnow() - timedelta(days=DatabaseConfig.CANDLE_RETENTION_DAYS)).timestamp()
            )
            cursor.execute("DELETE FROM candles WHERE timestamp < ?", (cutoff_timestamp,))
            stats['candles_deleted'] = cursor.rowcount
            logger.info(f"Deleted {stats['candles_deleted']} old candles")
            
            # Clean old signals
            cutoff_timestamp = int(
                (datetime.utcnow() - timedelta(days=DatabaseConfig.SIGNAL_RETENTION_DAYS)).timestamp()
            )
            cursor.execute("DELETE FROM signals WHERE timestamp < ?", (cutoff_timestamp,))
            stats['signals_deleted'] = cursor.rowcount
            logger.info(f"Deleted {stats['signals_deleted']} old signals")
            
            # Clean old alerts
            cutoff_timestamp = int(
                (datetime.utcnow() - timedelta(days=DatabaseConfig.ALERT_RETENTION_DAYS)).timestamp()
            )
            cursor.execute("DELETE FROM alerts WHERE triggered_at < ?", (cutoff_timestamp,))
            stats['alerts_deleted'] = cursor.rowcount
            logger.info(f"Deleted {stats['alerts_deleted']} old alerts")
            
            conn.commit()
            return stats
    
    @staticmethod
    def get_stats() -> Dict[str, int]:
        """
        Get database statistics.
        
        Returns:
            Dictionary with table record counts
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            stats = {}
            
            cursor.execute("SELECT COUNT(*) FROM candles")
            stats['candles'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM signals")
            stats['signals'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM alerts")
            stats['alerts'] = cursor.fetchone()[0]
            
            return stats
    
    @staticmethod
    def health_check() -> bool:
        """
        Check database health.
        
        Returns:
            True if database is healthy, False otherwise
        """
        try:
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False
