"""Telegram-уведомления о заказе.

Уведомление не зависит от POS: если POS лёг, заказ уже сохранён и персонал
всё равно получает сообщение со статусом pos_unavailable.

Dedupe по order_id не даёт повторной доставке создать второй «заказ» в чате.
Токен бота не логируется и не попадает в текст исключений.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from typing import Protocol

import httpx
from pydantic import BaseModel, Field

log = logging.getLogger("menio.notifications")


class NotificationLine(BaseModel):
    name: str
    quantity: int = Field(ge=1)


class NotificationOrder(BaseModel):
    order_id: uuid.UUID
    client_order_id: str
    table_label: str | None = None
    total: Decimal
    currency: str
    status: str = "created"
    items: list[NotificationLine] = Field(default_factory=list)


class TelegramTransport(Protocol):
    async def send_message(self, chat_id: str, text: str) -> None: ...


class NotificationDeduper(Protocol):
    async def claim(self, key: str) -> bool: ...

    async def release(self, key: str) -> None: ...


class InMemoryDeduper:
    def __init__(self) -> None:
        self._keys: set[str] = set()

    async def claim(self, key: str) -> bool:
        if key in self._keys:
            return False
        self._keys.add(key)
        return True

    async def release(self, key: str) -> None:
        self._keys.discard(key)


class RedisDeduper:
    def __init__(self, redis: object, ttl_seconds: int = 86400) -> None:
        self._redis = redis
        self._ttl = ttl_seconds

    async def claim(self, key: str) -> bool:
        return bool(await self._redis.set(key, "1", nx=True, ex=self._ttl))  # type: ignore[attr-defined]

    async def release(self, key: str) -> None:
        await self._redis.delete(key)  # type: ignore[attr-defined]


class HttpTelegramTransport:
    def __init__(
        self,
        token: str,
        *,
        timeout: float = 2.5,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._token = token
        self._timeout = timeout
        self._transport = transport

    async def send_message(self, chat_id: str, text: str) -> None:
        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(url, json={"chat_id": chat_id, "text": text})
                response.raise_for_status()
        except httpx.HTTPError as exc:
            # Не тащим URL с токеном в текст ошибки.
            raise NotificationError("Telegram недоступен") from exc


class NotificationError(Exception):
    pass


def format_order_message(order: NotificationOrder) -> str:
    lines = [f"Новый заказ {order.order_id}"]
    if order.table_label:
        lines.append(f"Стол: {order.table_label}")

    for item in order.items:
        lines.append(f"{item.quantity}× {item.name}")

    lines.append(f"Итого: {order.total} {order.currency}")

    if order.status == "pos_unavailable":
        lines.append("POS недоступен — заказ сохранён, повтор отправим автоматически.")
    else:
        lines.append(f"Статус: {order.status}")

    return "\n".join(lines)


class OrderNotifier:
    def __init__(
        self,
        transport: TelegramTransport,
        chat_id: str,
        deduper: NotificationDeduper,
    ) -> None:
        self._transport = transport
        self._chat_id = chat_id
        self._deduper = deduper

    async def notify_new_order(self, order: NotificationOrder) -> bool:
        key = f"menio:notify:order:{order.order_id}"
        if not await self._deduper.claim(key):
            return False

        try:
            await self._transport.send_message(self._chat_id, format_order_message(order))
        except Exception as exc:
            log.warning(
                "telegram notify failed",
                extra={"order_id": str(order.order_id), "error": type(exc).__name__},
            )
            await self._deduper.release(key)
            return False
        return True
