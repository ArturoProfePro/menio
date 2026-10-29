"""E-01: DTO и контракт платёжного порта."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from app.payments.dto import (
    Invoice,
    InvoiceRequest,
    PaymentStatus,
    RefundRequest,
    RefundResult,
    WebhookEvent,
    WebhookRequest,
)
from app.payments.port import PaymentProvider
from pydantic import ValidationError

ORDER_ID = uuid.UUID("ed000000-0000-4000-8000-000000000001")


class FakeProvider:
    name = "fake"

    async def create_invoice(self, request: InvoiceRequest) -> Invoice:
        return Invoice(provider_invoice_id=f"inv-{request.idempotency_key}")

    async def handle_webhook(self, request: WebhookRequest) -> WebhookEvent:
        return WebhookEvent(
            external_id="evt-1",
            order_id=ORDER_ID,
            amount=Decimal("100.00"),
            currency="KZT",
            status=PaymentStatus.PAID,
            payload_hash="hash",
        )

    async def refund(self, request: RefundRequest) -> RefundResult:
        return RefundResult(
            provider_refund_id="refund-1",
            amount=request.amount,
            currency=request.currency,
        )


def test_invoice_request_requires_decimal_money() -> None:
    request = InvoiceRequest(
        order_id=ORDER_ID,
        amount="100.00",
        currency="KZT",
        idempotency_key="order-1",
    )
    assert request.amount == Decimal("100.00")

    with pytest.raises(ValidationError):
        InvoiceRequest(
            order_id=ORDER_ID,
            amount=1.5,
            currency="KZT",
            idempotency_key="order-1",
        )

    with pytest.raises(ValidationError):
        InvoiceRequest(
            order_id=ORDER_ID,
            amount=Decimal("0"),
            currency="KZT",
            idempotency_key="order-1",
        )


def test_refund_is_separate_operation_with_amount_and_currency() -> None:
    refund = RefundRequest(
        payment_external_id="pay-1",
        amount="50.00",
        currency="KZT",
        idempotency_key="refund-1",
    )
    assert refund.amount == Decimal("50.00")


async def test_fake_provider_satisfies_port() -> None:
    provider = FakeProvider()
    assert isinstance(provider, PaymentProvider)

    invoice = await provider.create_invoice(
        InvoiceRequest(
            order_id=ORDER_ID,
            amount="100.00",
            currency="KZT",
            idempotency_key="order-1",
        )
    )
    assert invoice.provider_invoice_id == "inv-order-1"

    event = await provider.handle_webhook(WebhookRequest(raw_body=b"{}", signature="sig"))
    assert event.status is PaymentStatus.PAID

    result = await provider.refund(
        RefundRequest(
            payment_external_id="pay-1",
            amount="50.00",
            currency="KZT",
            idempotency_key="refund-1",
        )
    )
    assert result.provider_refund_id == "refund-1"


def test_port_has_three_operations() -> None:
    for method in ("create_invoice", "handle_webhook", "refund"):
        assert hasattr(PaymentProvider, method)
