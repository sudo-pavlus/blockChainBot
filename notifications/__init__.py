"""Notifications module for sending alerts and updates via various channels."""

from .telegram_bot import TelegramNotifier

__all__ = ["TelegramNotifier"]
