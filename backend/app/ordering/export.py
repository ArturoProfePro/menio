"""История заказов и CSV для Excel.

CSV: UTF-8 BOM + разделитель ``;`` — Excel открывает без «кракозябр» и без
ручной настройки списков. Фильтры: дата, точка, статус, стол.
"""

from __future__ import annotations

import csv
import io
import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction


class OrderFilter(BaseModel):
    date_from: date
    date_to: date
    venue_id: uuid.UUID | None = None
    status: str | None = Field(default=None, max_length=32)
    table_label: str | None = Field(default=None, max_length=32)

    @model_validator(mode="after")
    def dates_ordered(self) -> OrderFilter:
        if self.date_to < self.date_from:
            raise ValueError("date_to раньше date_from")
        return self


class OrderHistoryRow(BaseModel):
    id: uuid.UUID
    client_order_id: str
    status: str
    total: Decimal
    currency: str
    table_label: str | None
    customer_name: str | None = None
    created_at: datetime
    items_count: int


def month_filter(year: int, month: int, **kwargs: object) -> OrderFilter:
    if not 1 <= month <= 12:
        raise ValueError("месяц должен быть 1..12")

    start = date(year, month, 1)
    next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    end = next_month - timedelta(days=1)
    return OrderFilter(date_from=start, date_to=end, **kwargs)  # type: ignore[arg-type]


class OrderHistoryService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def list(self, tenant_id: uuid.UUID, filters: OrderFilter) -> list[OrderHistoryRow]:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            """
                            select o.id, o.client_order_id, o.status, o.total, o.currency,
                                   o.table_label, o.customer_name, o.created_at,
                                   count(oi.id) as items_count
                            from orders o
                            left join order_item oi on oi.order_id = o.id
                            where o.created_at >= cast(:date_from as timestamptz)
                              and o.created_at < cast(:date_to as date) + interval '1 day'
                              and (cast(:venue_id as uuid) is null
                                   or o.venue_id = cast(:venue_id as uuid))
                              and (cast(:status as text) is null
                                   or o.status = cast(:status as text))
                              and (cast(:table_label as text) is null
                                   or o.table_label = cast(:table_label as text))
                            group by o.id
                            order by o.created_at desc
                            """
                        ),
                        {
                            "date_from": filters.date_from,
                            "date_to": filters.date_to,
                            "venue_id": filters.venue_id,
                            "status": filters.status,
                            "table_label": filters.table_label,
                        },
                    )
                )
                .mappings()
                .all()
            )

        return [
            OrderHistoryRow(
                id=row["id"],
                client_order_id=str(row["client_order_id"]),
                status=str(row["status"]),
                total=Decimal(row["total"]),
                currency=str(row["currency"]),
                table_label=row["table_label"],
                customer_name=row["customer_name"],
                created_at=row["created_at"],
                items_count=int(row["items_count"]),
            )
            for row in rows
        ]

    @staticmethod
    def to_csv(rows: Sequence[OrderHistoryRow]) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
        writer.writerow(["id", "created_at", "status", "table", "total", "currency", "items"])
        for row in rows:
            writer.writerow(
                [
                    str(row.id),
                    row.created_at.isoformat(),
                    row.status,
                    row.table_label or "",
                    str(row.total),
                    row.currency,
                    row.items_count,
                ]
            )
        return "\ufeff" + buffer.getvalue()
