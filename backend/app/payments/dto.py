"""DTO платёжного порта.

Ни одного слова Kaspi/ApiPay/Webkassa: домен знает только счёт, вебхук и
возврат. Деньги — Decimal, валюта обязательна.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class PaymentStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"


class InvoiceRequest(BaseModel):
    order_id: uuid.UUID
    amount: Decimal = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    idempotency_key: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=255)
    return_url: str | None = Field(default=None, max_length=2048)

    @field_validator("amount", mode="before")
    @classmethod
    def reject_float(cls, value: object) -> object:
        if isinstance(value, float):
            raise ValueError("деньги передаются Decimal/строкой, не float")
        return value


class Invoice(BaseModel):
    provider_invoice_id: str = Field(min_length=1, max_length=128)
    status: PaymentStatus = PaymentStatus.PENDING
    payment_url: str | None = None
    qr_payload: str | None = None
    expires_at: datetime | None = None


class WebhookRequest(BaseModel):
    raw_body: bytes
    signature: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)


class WebhookEvent(BaseModel):
    external_id: str = Field(min_length=1, max_length=128)
    order_id: uuid.UUID | None = None
    amount: Decimal | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    status: PaymentStatus
    payload_hash: str = Field(min_length=1, max_length=64)
    raw: dict[str, Any] | None = None


class RefundRequest(BaseModel):
    payment_external_id: str = Field(min_length=1, max_length=128)
    amount: Decimal = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    reason: str | None = Field(default=None, max_length=255)
    idempotency_key: str = Field(min_length=1, max_length=128)

    @field_validator("amount", mode="before")
    @classmethod
    def reject_float(cls, value: object) -> object:
        if isinstance(value, float):
            raise ValueError("деньги передаются Decimal/строкой, не float")
        return value


class RefundResult(BaseModel):
    provider_refund_id: str = Field(min_length=1, max_length=128)
    status: PaymentStatus = PaymentStatus.REFUNDED
    amount: Decimal
    currency: str = Field(pattern=r"^[A-Z]{3}$")
