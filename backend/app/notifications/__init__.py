"""Уведомления персоналу: Telegram с dedupe по заказу."""

from app.notifications.telegram import (
    HttpTelegramTransport,
    InMemoryDeduper,
    NotificationDeduper,
    NotificationError,
    NotificationLine,
    NotificationOrder,
    OrderNotifier,
    TelegramTransport,
    format_order_message,
)

__all__ = [
    "HttpTelegramTransport",
    "InMemoryDeduper",
    "NotificationDeduper",
    "NotificationError",
    "NotificationLine",
    "NotificationOrder",
    "OrderNotifier",
    "TelegramTransport",
    "format_order_message",
]
