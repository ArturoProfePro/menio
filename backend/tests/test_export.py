"""D-06: история заказов, фильтры и CSV для Excel."""

from __future__ import annotations

import csv
import io
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from app.ordering.export import OrderHistoryService, month_filter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("ea000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("ea000000-0000-4000-8000-000000000011")
ORDER_1 = uuid.UUID("ea000000-0000-4000-8000-000000000021")
ORDER_2 = uuid.UUID("ea000000-0000-4000-8000-000000000022")
ORDER_3 = uuid.UUID("ea000000-0000-4000-8000-000000000023")


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from order_item where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from orders where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from venue where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'export', 'Export')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )

        rows = (
            (
                ORDER_1,
                "c-1",
                "accepted",
                "100.00",
                "1",
                datetime(2026, 10, 5, 12, tzinfo=UTC),
                1,
                "Алия",
            ),
            (
                ORDER_2,
                "c-2",
                "cancelled",
                "200.00",
                "2",
                datetime(2026, 10, 15, 12, tzinfo=UTC),
                2,
                None,
            ),
            (
                ORDER_3,
                "c-3",
                "accepted",
                "300.00",
                "1",
                datetime(2026, 11, 2, 12, tzinfo=UTC),
                1,
                None,
            ),
        )
        for order_id, client_id, status, total, table, created, items, customer_name in rows:
            await conn.execute(
                text(
                    """
                    insert into orders
                      (id, tenant_id, venue_id, client_order_id, status, total,
                       currency, table_label, customer_name, created_at, updated_at)
                    values
                      (:id, :tenant_id, :venue_id, :client_id, :status, :total,
                       'KZT', :table, :customer_name, :created, :created)
                    """
                ),
                {
                    "id": order_id,
                    "tenant_id": TENANT_ID,
                    "venue_id": VENUE_ID,
                    "client_id": client_id,
                    "status": status,
                    "total": total,
                    "table": table,
                    "customer_name": customer_name,
                    "created": created,
                },
            )
            for index in range(items):
                await conn.execute(
                    text(
                        """
                        insert into order_item
                          (tenant_id, order_id, name, price, quantity)
                        values
                          (:tenant_id, :order_id, :name, '100.00', 1)
                        """
                    ),
                    {
                        "tenant_id": TENANT_ID,
                        "order_id": order_id,
                        "name": f"Блюдо {index}",
                    },
                )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[OrderHistoryService, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield OrderHistoryService(engine), engine
    finally:
        await _cleanup(engine)


async def test_filters_by_date_status_and_table(world: tuple[OrderHistoryService, AsyncEngine]) -> None:
    service, _ = world
    october = month_filter(2026, 10)

    all_october = await service.list(TENANT_ID, october)
    assert {row.id for row in all_october} == {ORDER_1, ORDER_2}
    assert next(row for row in all_october if row.id == ORDER_2).items_count == 2
    assert next(row for row in all_october if row.id == ORDER_1).customer_name == "Алия"

    accepted = await service.list(TENANT_ID, october.model_copy(update={"status": "accepted"}))
    assert [row.id for row in accepted] == [ORDER_1]

    table_two = await service.list(TENANT_ID, october.model_copy(update={"table_label": "2"}))
    assert [row.id for row in table_two] == [ORDER_2]


async def test_month_filter_does_not_capture_next_month(
    world: tuple[OrderHistoryService, AsyncEngine],
) -> None:
    service, _ = world
    rows = await service.list(TENANT_ID, month_filter(2026, 10))
    assert ORDER_3 not in {row.id for row in rows}


async def test_csv_is_excel_ready(world: tuple[OrderHistoryService, AsyncEngine]) -> None:
    service, _ = world
    rows = await service.list(TENANT_ID, month_filter(2026, 10))
    payload = service.to_csv(rows)

    assert payload.startswith("\ufeff")
    parsed = list(csv.reader(io.StringIO(payload.lstrip("\ufeff")), delimiter=";"))
    assert parsed[0] == ["id", "created_at", "status", "table", "total", "currency", "items"]
    assert len(parsed) == 3
    assert parsed[1][2] in {"accepted", "cancelled"}
