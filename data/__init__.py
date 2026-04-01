"""
Data layer module for the Crypto Trading Bot.
Provides database access and data management functionality.
"""

from data.database import (
    Database,
    DatabaseConnection,
    get_connection,
)
from data.persistence import DataPersistenceManager

__all__ = [
    "Database",
    "DatabaseConnection",
    "get_connection",
    "DataPersistenceManager",
]
