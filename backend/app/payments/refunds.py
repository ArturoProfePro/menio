"""Возвраты: отдельная запись ledger со ссылкой на payment_id.

Повторный возврат того же платежа запрещён (частичные возвраты по позициям —
вне текущего объёма). Баланс не уменьшается полем — только новой записью.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from app.core.tenancy.context import tenant_transaction
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


class RefundError(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"возврат отклонён: {reason}")


class RefundView(BaseModel):
    id: uuid.UUID
    payment_id: uuid.UUID
    order_id: uuid.UUID | None
    amount: Decimal
    currency: str
    entry_type: str
    created_at: datetime


class RefundService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def refund(
        self,
        tenant_id: uuid.UUID,
        payment_id: uuid.UUID,
        amount: Decimal,
        currency: str,
    ) -> RefundView:
        if amount <= 0:
            raise RefundError("amount_must_be_positive")

        async with tenant_transaction(self._engine, tenant_id) as conn:
            credit = (
                (
                    await conn.execute(
                        text(
                            """
                            select order_id, amount, currency
                            from ledger_entry
                            where tenant_id = :tenant_id
                              and payment_id = :payment_id
                              and entry_type = 'credit'
                            order by created_at
                            limit 1
                            """
                        ),
                        {"tenant_id": tenant_id, "payment_id": payment_id},
                    )
                )
                .mappings()
                .first()
            )
            if credit is None:
                raise RefundError("payment_not_found")

            existing = (
                await conn.execute(
                    text(
                        """
                        select count(*) from ledger_entry
                        where tenant_id = :tenant_id
                          and payment_id = :payment_id
                          and entry_type = 'refund'
                        """
                    ),
                    {"tenant_id": tenant_id, "payment_id": payment_id},
                )
            ).scalar_one()
            if existing:
                raise RefundError("already_refunded")

            if currency != credit["currency"]:
                raise RefundError("currency_mismatch")
            if amount > credit["amount"]:
                raise RefundError("amount_exceeds_paid")

            row = (
                (
                    await conn.execute(
                        text(
                            """
                            insert into ledger_entry
                              (tenant_id, payment_id, order_id, entry_type,
                               amount, currency)
                            values
                              (:tenant_id, :payment_id, :order_id, 'refund',
                               :amount, :currency)
                            returning id, payment_id, order_id, amount, currency,
                                      entry_type, created_at
                            """
                        ),
                        {
                            "tenant_id": tenant_id,
                            "payment_id": payment_id,
                            "order_id": credit["order_id"],
                            "amount": amount,
                            "currency": currency,
                        },
                    )
                )
                .mappings()
                .one()
            )
        return RefundView(**row)
