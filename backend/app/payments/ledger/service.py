"""Derived balance: никакого поля balance, только сумма ledger_entry.

``credit`` увеличивает баланс, ``debit`` и ``refund`` уменьшают. Записи
append-only на уровне прав роли приложения (A-04).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from app.core.tenancy.context import tenant_transaction
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


class LedgerEntryType(StrEnum):
    CREDIT = "credit"
    DEBIT = "debit"
    REFUND = "refund"


class LedgerEntryInput(BaseModel):
    entry_type: LedgerEntryType
    amount: Decimal = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    payment_id: uuid.UUID | None = None
    order_id: uuid.UUID | None = None


class LedgerEntryView(BaseModel):
    id: uuid.UUID
    entry_type: str
    amount: Decimal
    currency: str
    payment_id: uuid.UUID | None
    order_id: uuid.UUID | None
    created_at: datetime


class LedgerService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def append(self, tenant_id: uuid.UUID, entry: LedgerEntryInput) -> LedgerEntryView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """
                            insert into ledger_entry
                              (tenant_id, payment_id, order_id, entry_type, amount, currency)
                            values
                              (:tenant_id, :payment_id, :order_id, :entry_type, :amount, :currency)
                            returning id, entry_type, amount, currency, payment_id, order_id,
                                      created_at
                            """
                        ),
                        {
                            "tenant_id": tenant_id,
                            "payment_id": entry.payment_id,
                            "order_id": entry.order_id,
                            "entry_type": entry.entry_type.value,
                            "amount": entry.amount,
                            "currency": entry.currency,
                        },
                    )
                )
                .mappings()
                .one()
            )
        return LedgerEntryView(**row)

    async def balance(self, tenant_id: uuid.UUID, currency: str) -> Decimal:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            return (
                await conn.execute(
                    text(
                        """
                        select coalesce(sum(
                          case when entry_type = 'credit' then amount else -amount end
                        ), 0)
                        from ledger_entry
                        where tenant_id = :tenant_id and currency = :currency
                        """
                    ),
                    {"tenant_id": tenant_id, "currency": currency},
                )
            ).scalar_one()

    async def entries(self, tenant_id: uuid.UUID, currency: str) -> list[LedgerEntryView]:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            """
                            select id, entry_type, amount, currency, payment_id, order_id,
                                   created_at
                            from ledger_entry
                            where tenant_id = :tenant_id and currency = :currency
                            order by created_at, id
                            """
                        ),
                        {"tenant_id": tenant_id, "currency": currency},
                    )
                )
                .mappings()
                .all()
            )
        return [LedgerEntryView(**row) for row in rows]
