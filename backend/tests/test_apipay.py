"""E-02: ApiPay sandbox-адаптер."""

from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Any

import httpx
import pytest
from app.payments.apipay import ApiPayAdapter, ApiPayError, WebhookSignatureError
from app.payments.apipay.adapter import sign_body
from app.payments.dto import InvoiceRequest, PaymentStatus, RefundRequest, WebhookRequest

ORDER_ID = uuid.UUID("ee000000-0000-4000-8000-000000000001")
KEY = "apipay-secret-key"
WEBHOOK_SECRET = "webhook-secret"


def _adapter(handler: Any) -> ApiPayAdapter:
    return ApiPayAdapter(
        base_url="https://sandbox.apipay.test",
        api_key=KEY,
        webhook_secret=WEBHOOK_SECRET,
        transport=httpx.MockTransport(handler),
    )


def _invoice_request() -> InvoiceRequest:
    return InvoiceRequest(
        order_id=ORDER_ID,
        amount="5800.00",
        currency="KZT",
        idempotency_key="order-1",
        return_url="https://guest.test/order-1",
    )


async def test_create_invoice_returns_link_and_qr() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["auth"] = request.headers.get("authorization")
        captured["idempotency"] = request.headers.get("idempotency-key")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "id": "inv-1",
                "status": "pending",
                "payment_url": "https://pay.test/inv-1",
                "qr_payload": "000201...",
            },
        )

    invoice = await _adapter(handler).create_invoice(_invoice_request())

    assert invoice.provider_invoice_id == "inv-1"
    assert invoice.payment_url == "https://pay.test/inv-1"
    assert invoice.qr_payload == "000201..."
    assert captured["auth"] == f"Bearer {KEY}"
    assert captured["idempotency"] == "order-1"
    assert captured["body"]["amount"] == "5800.00"


async def test_status_and_refund() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"id": "inv-1", "status": "paid"})
        return httpx.Response(
            200,
            json={"id": "refund-1", "status": "refunded", "amount": "50.00", "currency": "KZT"},
        )

    adapter = _adapter(handler)
    assert await adapter.get_invoice_status("inv-1") is PaymentStatus.PAID

    refund = await adapter.refund(
        RefundRequest(
            payment_external_id="inv-1",
            amount="50.00",
            currency="KZT",
            idempotency_key="refund-1",
        )
    )
    assert refund.provider_refund_id == "refund-1"
    assert refund.amount == Decimal("50.00")


async def test_webhook_signature_is_checked_before_parsing() -> None:
    body = json.dumps(
        {
            "id": "evt-1",
            "order_id": str(ORDER_ID),
            "amount": "5800.00",
            "currency": "KZT",
            "status": "paid",
        }
    ).encode()

    adapter = _adapter(lambda request: httpx.Response(200))
    valid = WebhookRequest(raw_body=body, signature=sign_body(body, WEBHOOK_SECRET))
    event = await adapter.handle_webhook(valid)

    assert event.external_id == "evt-1"
    assert event.status is PaymentStatus.PAID
    assert event.amount == Decimal("5800.00")
    assert len(event.payload_hash) == 64

    with pytest.raises(WebhookSignatureError):
        await adapter.handle_webhook(WebhookRequest(raw_body=body, signature="bad"))


async def test_http_error_does_not_leak_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    with pytest.raises(ApiPayError) as exc:
        await _adapter(handler).create_invoice(_invoice_request())

    assert KEY not in str(exc.value)
