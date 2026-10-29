"""D-05: Telegram-уведомления и dedupe по заказу."""

from __future__ import annotations

import uuid
from decimal import Decimal

import httpx
import pytest
from app.notifications import (
    HttpTelegramTransport,
    InMemoryDeduper,
    NotificationError,
    NotificationLine,
    NotificationOrder,
    OrderNotifier,
    format_order_message,
)

ORDER_ID = uuid.UUID("e6000000-0000-4000-8000-000000000001")


class FakeTransport:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.messages: list[tuple[str, str]] = []

    async def send_message(self, chat_id: str, text: str) -> None:
        if self.fail:
            raise NotificationError("down")
        self.messages.append((chat_id, text))


def _order(status: str = "created") -> NotificationOrder:
    return NotificationOrder(
        order_id=ORDER_ID,
        client_order_id="client-1",
        table_label="7",
        total=Decimal("5800.00"),
        currency="KZT",
        status=status,
        items=[NotificationLine(name="Плов", quantity=2)],
    )


async def test_duplicate_delivery_does_not_send_twice() -> None:
    transport = FakeTransport()
    notifier = OrderNotifier(transport, "chat-1", InMemoryDeduper())

    assert await notifier.notify_new_order(_order()) is True
    assert await notifier.notify_new_order(_order()) is False
    assert len(transport.messages) == 1
    assert str(ORDER_ID) in transport.messages[0][1]


async def test_pos_down_order_still_reaches_staff() -> None:
    transport = FakeTransport()
    notifier = OrderNotifier(transport, "chat-1", InMemoryDeduper())

    assert await notifier.notify_new_order(_order("pos_unavailable")) is True
    text = transport.messages[0][1]
    assert "POS недоступен" in text
    assert "заказ сохранён" in text


async def test_failed_send_can_be_retried() -> None:
    transport = FakeTransport(fail=True)
    notifier = OrderNotifier(transport, "chat-1", InMemoryDeduper())

    assert await notifier.notify_new_order(_order()) is False

    transport.fail = False
    assert await notifier.notify_new_order(_order()) is True
    assert len(transport.messages) == 1


def test_message_has_no_secrets_or_pii() -> None:
    text = format_order_message(_order("pos_unavailable"))
    assert "Плов" in text
    assert "5800.00 KZT" in text
    assert "bot" not in text
    assert "+7" not in text


async def test_http_transport_hides_token_in_error() -> None:
    def ok(request: httpx.Request) -> httpx.Response:
        assert "sendMessage" in str(request.url)
        return httpx.Response(200, json={"ok": True})

    await HttpTelegramTransport(
        "secret-token",
        transport=httpx.MockTransport(ok),
    ).send_message("chat-1", "hello")

    def fail(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"ok": False})

    with pytest.raises(NotificationError) as exc:
        await HttpTelegramTransport(
            "secret-token",
            transport=httpx.MockTransport(fail),
        ).send_message("chat-1", "hello")

    assert "secret-token" not in str(exc.value)
