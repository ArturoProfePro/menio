"""Контракт платёжного провайдера.

Адаптер сам проверяет подпись/формат вебхука и возвращает нормализованный
``WebhookEvent``. Домен не знает имён провайдеров и их протоколов.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.payments.dto import (
    Invoice,
    InvoiceRequest,
    RefundRequest,
    RefundResult,
    WebhookEvent,
    WebhookRequest,
)


@runtime_checkable
class PaymentProvider(Protocol):
    @property
    def name(self) -> str:
        """Внутреннее имя провайдера для payment.provider, не публичный API."""

    async def create_invoice(self, request: InvoiceRequest) -> Invoice:
        """Создать счёт/QR. Идемпотентность — по idempotency_key."""

    async def handle_webhook(self, request: WebhookRequest) -> WebhookEvent:
        """Проверить подпись и вернуть нормализованное событие."""

    async def refund(self, request: RefundRequest) -> RefundResult:
        """Вернуть деньги. Возврат — отдельная операция, не минус баланс."""
