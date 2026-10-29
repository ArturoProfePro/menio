"""Аналитика считается из тех же orders/order_item, что и история."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction

ZERO = Decimal("0.00")


class AnalyticsFilter(BaseModel):
    date_from: date
    date_to: date
    venue_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def dates_ordered(self) -> AnalyticsFilter:
        if self.date_to < self.date_from:
            raise ValueError("date_to раньше date_from")
        return self


class TopItem(BaseModel):
    name: str
    quantity: int
    revenue: Decimal


class AnalyticsSummary(BaseModel):
    orders: int
    revenue: Decimal
    average_check: Decimal
    top_items: list[TopItem] = Field(default_factory=list)


class AnalyticsService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def summary(
        self,
        tenant_id: uuid.UUID,
        filters: AnalyticsFilter,
    ) -> AnalyticsSummary:
        params = {
            "date_from": filters.date_from,
            "date_to": filters.date_to,
            "venue_id": filters.venue_id,
        }
        where = """
            o.created_at >= cast(:date_from as timestamptz)
            and o.created_at < cast(:date_to as date) + interval '1 day'
            and (cast(:venue_id as uuid) is null or o.venue_id = cast(:venue_id as uuid))
        """

        async with tenant_transaction(self._engine, tenant_id) as conn:
            totals = (
                (
                    await conn.execute(
                        text(
                            f"""
                            select count(*) as orders, coalesce(sum(o.total), 0) as revenue
                            from orders o
                            where {where}
                            """
                        ),
                        params,
                    )
                )
                .mappings()
                .one()
            )

            top_rows = (
                (
                    await conn.execute(
                        text(
                            f"""
                            select oi.name,
                                   sum(oi.quantity) as quantity,
                                   sum(oi.price * oi.quantity) as revenue
                            from order_item oi
                            join orders o on o.id = oi.order_id
                            where {where}
                            group by oi.name
                            order by quantity desc, revenue desc
                            limit 10
                            """
                        ),
                        params,
                    )
                )
                .mappings()
                .all()
            )

        orders = int(totals["orders"])
        revenue = Decimal(totals["revenue"]).quantize(Decimal("0.01"))
        average = (revenue / orders).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if orders else ZERO

        return AnalyticsSummary(
            orders=orders,
            revenue=revenue,
            average_check=average,
            top_items=[
                TopItem(
                    name=str(row["name"]),
                    quantity=int(row["quantity"]),
                    revenue=Decimal(row["revenue"]).quantize(Decimal("0.01")),
                )
                for row in top_rows
            ],
        )
