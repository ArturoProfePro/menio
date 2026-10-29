"""D-07: аналитика сходится с историей заказов."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from app.analytics import AnalyticsFilter, AnalyticsService
from app.ordering.export import OrderFilter, OrderHistoryService
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("eb000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("eb000000-0000-4000-8000-000000000011")
ORDER_1 = uuid.UUID("eb000000-0000-4000-8000-000000000021")
ORDER_2 = uuid.UUID("eb000000-0000-4000-8000-000000000022")
ORDER_3 = uuid.UUID("eb000000-0000-4000-8000-000000000023")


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
            text("insert into tenant (id, slug, name) values (:id, 'analytics', 'Analytics')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )

        rows = (
            (ORDER_1, "c-1", "100.00", datetime(2026, 10, 5, 12, tzinfo=UTC)),
            (ORDER_2, "c-2", "200.00", datetime(2026, 10, 15, 12, tzinfo=UTC)),
            (ORDER_3, "c-3", "300.00", datetime(2026, 11, 2, 12, tzinfo=UTC)),
        )
        for order_id, client_id, total, created in rows:
            await conn.execute(
                text(
                    """
                    insert into orders
                      (id, tenant_id, venue_id, client_order_id, status, total,
                       currency, created_at, updated_at)
                    values
                      (:id, :tenant_id, :venue_id, :client_id, 'accepted', :total,
                       'KZT', :created, :created)
                    """
                ),
                {
                    "id": order_id,
                    "tenant_id": TENANT_ID,
                    "venue_id": VENUE_ID,
                    "client_id": client_id,
                    "total": total,
                    "created": created,
                },
            )

        for order_id, quantity in ((ORDER_1, 1), (ORDER_2, 2), (ORDER_3, 1)):
            await conn.execute(
                text(
                    """
                    insert into order_item
                      (tenant_id, order_id, name, price, quantity)
                    values
                      (:tenant_id, :order_id, 'Плов', '100.00', :quantity)
                    """
                ),
                {"tenant_id": TENANT_ID, "order_id": order_id, "quantity": quantity},
            )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[AnalyticsService, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield AnalyticsService(engine), engine
    finally:
        await _cleanup(engine)


async def test_summary_matches_history_to_the_kopeck(
    world: tuple[AnalyticsService, AsyncEngine],
) -> None:
    analytics, engine = world
    filters = AnalyticsFilter(date_from=date(2026, 10, 1), date_to=date(2026, 10, 31))

    summary = await analytics.summary(TENANT_ID, filters)

    assert summary.orders == 2
    assert summary.revenue == Decimal("300.00")
    assert summary.average_check == Decimal("150.00")
    assert summary.top_items[0].name == "Плов"
    assert summary.top_items[0].quantity == 3
    assert summary.top_items[0].revenue == Decimal("300.00")

    history = await OrderHistoryService(engine).list(
        TENANT_ID,
        OrderFilter(date_from=filters.date_from, date_to=filters.date_to),
    )
    assert sum((row.total for row in history), Decimal("0")) == summary.revenue
