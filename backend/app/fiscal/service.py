"""Фискализация не отменяет заказ.

Ошибка ОФД переводит чек в очередь; заказ остаётся. Позиция без НТИН уходит
как услуга (``is_service=True``), а не ломает чек.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from typing import Protocol

from pydantic import BaseModel, Field, field_validator

log = logging.getLogger("menio.fiscal")


class ReceiptLine(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    price: Decimal = Field(ge=0)
    quantity: int = Field(gt=0)
    ntin: str | None = Field(default=None, max_length=32)

    @field_validator("price", mode="before")
    @classmethod
    def reject_float(cls, value: object) -> object:
        if isinstance(value, float):
            raise ValueError("деньги — Decimal/строка, не float")
        return value

    @property
    def is_service(self) -> bool:
        return not self.ntin


class ReceiptRequest(BaseModel):
    order_id: uuid.UUID
    amount: Decimal = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    idempotency_key: str = Field(min_length=1, max_length=128)
    lines: list[ReceiptLine] = Field(min_length=1)


class Receipt(BaseModel):
    receipt_id: str = Field(min_length=1, max_length=128)
    url: str | None = None
    status: str = "created"


class FiscalResult(BaseModel):
    status: str
    order_id: uuid.UUID
    receipt: Receipt | None = None


class FiscalProvider(Protocol):
    async def create_receipt(self, request: ReceiptRequest) -> Receipt: ...


class InMemoryFiscalQueue:
    def __init__(self) -> None:
        self._items: list[tuple[uuid.UUID, ReceiptRequest]] = []

    async def enqueue(self, tenant_id: uuid.UUID, request: ReceiptRequest) -> None:
        self._items.append((tenant_id, request))

    async def pop(self) -> tuple[uuid.UUID, ReceiptRequest] | None:
        return self._items.pop(0) if self._items else None

    def __len__(self) -> int:
        return len(self._items)


class FiscalService:
    def __init__(self, queue: InMemoryFiscalQueue) -> None:
        self._queue = queue

    async def create(
        self,
        tenant_id: uuid.UUID,
        request: ReceiptRequest,
        provider: FiscalProvider,
    ) -> FiscalResult:
        try:
            receipt = await provider.create_receipt(request)
        except Exception as exc:
            log.warning(
                "fiscal receipt failed, queued",
                extra={"order_id": str(request.order_id), "error": type(exc).__name__},
            )
            await self._queue.enqueue(tenant_id, request)
            return FiscalResult(status="queued", order_id=request.order_id)
        return FiscalResult(status="created", order_id=request.order_id, receipt=receipt)

    async def process_next(self, provider: FiscalProvider) -> bool:
        item = await self._queue.pop()
        if item is None:
            return False
        tenant_id, request = item
        try:
            await provider.create_receipt(request)
        except Exception as exc:
            log.warning(
                "fiscal retry failed",
                extra={"order_id": str(request.order_id), "error": type(exc).__name__},
            )
            await self._queue.enqueue(tenant_id, request)
            return False
        return True
