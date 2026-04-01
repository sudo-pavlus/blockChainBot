"""
Logging configuration for the Crypto Trading Bot.
Sets up structured logging with rotating file handlers and console output.
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional

from config import BotConfig, LOGS_DIR


# Color codes for console output
class Colors:
    """ANSI color codes for console logging."""
    
    RESET = "\033[0m"
    DEBUG = "\033[36m"      # Cyan
    INFO = "\033[32m"       # Green
    WARNING = "\033[33m"    # Yellow
    ERROR = "\033[31m"      # Red
    CRITICAL = "\033[35m"   # Magenta


class ColoredFormatter(logging.Formatter):
    """Custom formatter with colored output for console logging."""
    
    COLORS = {
        logging.DEBUG: Colors.DEBUG,
        logging.INFO: Colors.INFO,
        logging.WARNING: Colors.WARNING,
        logging.ERROR: Colors.ERROR,
        logging.CRITICAL: Colors.CRITICAL,
    }
    
    FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with color."""
        color = self.COLORS.get(record.levelno, Colors.RESET)
        record.levelname = f"{color}{record.levelname}{Colors.RESET}"
        formatter = logging.Formatter(self.FORMAT, self.DATE_FORMAT)
        return formatter.format(record)


class PlainFormatter(logging.Formatter):
    """Plain formatter for file logging without colors."""
    
    FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
    
    def __init__(self):
        super().__init__(self.FORMAT, self.DATE_FORMAT)


# Component-to-logfile mapping
COMPONENT_LOG_FILES = {
    "market_data": "market_data.log",
    "trading": "trading.log",
    "scheduler": "scheduler.log",
    "alerts": "alerts.log",
}

# Default log file for all other components
DEFAULT_LOG_FILE = "general.log"

# Global logger registry
_loggers: dict[str, logging.Logger] = {}
_initialized = False


def setup_logging(log_level: str = "INFO") -> None:
    """
    Initialize logging system with rotating file handlers and console output.
    
    Creates separate log files for each component and a general log file.
    Sets up console logging with colors for development.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
                  Defaults to BotConfig.LOG_LEVEL if not provided.
    """
    global _initialized
    
    if _initialized:
        return
    
    # Use provided level or fall back to config
    log_level = log_level if log_level else BotConfig.LOG_LEVEL
    level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Create console handler with colors
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(ColoredFormatter())
    root_logger.addHandler(console_handler)
    
    # Create rotating file handlers for each component
    for component, log_file in COMPONENT_LOG_FILES.items():
        log_path = LOGS_DIR / log_file
        
        # Create rotating file handler (10MB per file, keep 5 backups)
        file_handler = logging.handlers.RotatingFileHandler(
            filename=log_path,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(PlainFormatter())
        
        # Get logger for this component and attach handler
        component_logger = logging.getLogger(component)
        component_logger.addHandler(file_handler)
        component_logger.setLevel(level)
        component_logger.propagate = False  # Don't propagate to root
        
        # Add console output
        component_logger.addHandler(console_handler)
    
    # Create rotating file handler for general logs
    general_log_path = LOGS_DIR / DEFAULT_LOG_FILE
    general_handler = logging.handlers.RotatingFileHandler(
        filename=general_log_path,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5
    )
    general_handler.setLevel(level)
    general_handler.setFormatter(PlainFormatter())
    
    # Attach to root logger
    root_logger.addHandler(general_handler)
    
    _initialized = True


def get_logger(name: str) -> logging.Logger:
    """
    Get or create a logger for a specific component.
    
    Automatically routes logs to appropriate log files based on component name.
    Falls back to general.log for unmapped components.
    
    Args:
        name: Logger name (typically module name or component name).
              Examples: 'market_data', 'trading', 'scheduler', 'alerts'
    
    Returns:
        Configured logger instance.
    
    Example:
        >>> logger = get_logger('market_data')
        >>> logger.info('Fetched BTC price: $68,589')
        # Output: 2026-04-01 10:30:45 | INFO | market_data | Fetched BTC price: $68,589
    """
    global _loggers
    
    # Ensure logging is initialized
    if not _initialized:
        setup_logging()
    
    # Return cached logger if available
    if name in _loggers:
        return _loggers[name]
    
    # Create or get logger
    logger = logging.getLogger(name)
    
    # Determine log file for this component
    log_file = COMPONENT_LOG_FILES.get(name, DEFAULT_LOG_FILE)
    log_path = LOGS_DIR / log_file
    
    # Check if handlers already exist
    has_file_handler = any(
        isinstance(h, logging.handlers.RotatingFileHandler)
        for h in logger.handlers
    )
    
    # Add rotating file handler if not present
    if not has_file_handler:
        file_handler = logging.handlers.RotatingFileHandler(
            filename=log_path,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5
        )
        file_handler.setLevel(getattr(logging, BotConfig.LOG_LEVEL.upper(), logging.INFO))
        file_handler.setFormatter(PlainFormatter())
        logger.addHandler(file_handler)
    
    # Add console handler if not present
    has_console_handler = any(
        isinstance(h, logging.StreamHandler) and not isinstance(h, logging.handlers.RotatingFileHandler)
        for h in logger.handlers
    )
    
    if not has_console_handler:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, BotConfig.LOG_LEVEL.upper(), logging.INFO))
        console_handler.setFormatter(ColoredFormatter())
        logger.addHandler(console_handler)
    
    # Configure logger
    logger.setLevel(getattr(logging, BotConfig.LOG_LEVEL.upper(), logging.INFO))
    logger.propagate = False
    
    # Cache logger
    _loggers[name] = logger
    
    return logger


# Initialize logging on module import
setup_logging(BotConfig.LOG_LEVEL)
