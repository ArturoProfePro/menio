"""ApiPay sandbox-адаптер.

Протокол изолирован здесь: домен видит только PaymentProvider. Ключ и
webhook-secret приходят из env/secret store, в URL логов и тексты ошибок не
попадают.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx
from app.payments.dto import (
    Invoice,
    InvoiceRequest,
    PaymentStatus,
    RefundRequest,
    RefundResult,
    WebhookEvent,
    WebhookRequest,
)

STATUS_MAP = {
    "pending": PaymentStatus.PENDING,
    "paid": PaymentStatus.PAID,
    "failed": PaymentStatus.FAILED,
    "refunded": PaymentStatus.REFUNDED,
}


class ApiPayError(Exception):
    pass


class WebhookSignatureError(ApiPayError):
    pass


def sign_body(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


class ApiPayAdapter:
    name = "apipay"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        webhook_secret: str,
        timeout: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._webhook_secret = webhook_secret
        self._timeout = timeout
        self._transport = transport

    async def create_invoice(self, request: InvoiceRequest) -> Invoice:
        payload = await self._request(
            "POST",
            "/invoices",
            body={
                "order_id": str(request.order_id),
                "amount": str(request.amount),
                "currency": request.currency,
                "idempotency_key": request.idempotency_key,
                "description": request.description,
                "return_url": request.return_url,
            },
            idempotency_key=request.idempotency_key,
        )
        return Invoice(
            provider_invoice_id=str(payload["id"]),
            status=STATUS_MAP.get(str(payload.get("status")), PaymentStatus.PENDING),
            payment_url=payload.get("payment_url"),
            qr_payload=payload.get("qr_payload"),
            expires_at=_parse_dt(payload.get("expires_at")),
        )

    async def get_invoice_status(self, provider_invoice_id: str) -> PaymentStatus:
        payload = await self._request("GET", f"/invoices/{provider_invoice_id}")
        return STATUS_MAP.get(str(payload.get("status")), PaymentStatus.PENDING)

    async def handle_webhook(self, request: WebhookRequest) -> WebhookEvent:
        expected = sign_body(request.raw_body, self._webhook_secret)
        if not request.signature or not hmac.compare_digest(expected, request.signature):
            raise WebhookSignatureError("неверная подпись вебхука")

        payload: dict[str, Any] = json.loads(request.raw_body)
        order_raw = payload.get("order_id")
        return WebhookEvent(
            external_id=str(payload["id"]),
            order_id=uuid.UUID(str(order_raw)) if order_raw else None,
            amount=Decimal(str(payload["amount"])) if payload.get("amount") is not None else None,
            currency=payload.get("currency"),
            status=STATUS_MAP.get(str(payload.get("status")), PaymentStatus.PENDING),
            payload_hash=hashlib.sha256(request.raw_body).hexdigest(),
            raw=None,
        )

    async def refund(self, request: RefundRequest) -> RefundResult:
        payload = await self._request(
            "POST",
            "/refunds",
            body={
                "payment_id": request.payment_external_id,
                "amount": str(request.amount),
                "currency": request.currency,
                "reason": request.reason,
            },
            idempotency_key=request.idempotency_key,
        )
        return RefundResult(
            provider_refund_id=str(payload["id"]),
            status=STATUS_MAP.get(str(payload.get("status")), PaymentStatus.REFUNDED),
            amount=Decimal(str(payload["amount"])),
            currency=str(payload["currency"]),
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.request(method, path, json=body, headers=headers)
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ApiPayError("ApiPay недоступен или вернул некорректный ответ") from exc

        if not isinstance(data, dict):
            raise ApiPayError("ApiPay вернул некорректный ответ")
        return data


def _parse_dt(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
