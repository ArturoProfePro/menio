"""D-03: шина событий, replay Last-Event-ID и события заказа."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from app.core.tenancy.context import tenant_transaction
from app.ordering.cart import CartLineRequest, CartRequest, CartService
from app.ordering.events import OrderEvent, OrderEventBus
from app.ordering.queue import InMemoryPosRetryQueue
from app.ordering.schemas import CreateOrderRequest
from app.ordering.service import OrderService
from app.pos.dto import (
    PosCapabilities,
    PosMenu,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListUpdate,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("c9000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("c9000000-0000-4000-8000-000000000011")


class FakePos:
    capabilities = PosCapabilities(ordering=True)

    async def pull_menu(self) -> PosMenu:
        raise NotImplementedError

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        return PosOrderResult(pos_order_id="pos-1", status="accepted")

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        raise NotImplementedError

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        raise NotImplementedError


async def _collect(bus: OrderEventBus, last: int, count: int) -> list[OrderEvent]:
    iterator = bus.subscribe(TENANT_ID, last)
    try:
        return [await asyncio.wait_for(anext(iterator), timeout=1) for _ in range(count)]
    finally:
        await iterator.aclose()


async def test_replay_returns_only_events_after_last_id() -> None:
    bus = OrderEventBus()
    order_id = uuid.uuid4()
    for index in range(3):
        await bus.publish(TENANT_ID, "order.status", order_id, f"s{index}")

    replayed = await _collect(bus, 1, 2)
    assert [event.seq for event in replayed] == [2, 3]
    assert [event.status for event in replayed] == ["s1", "s2"]


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from order_item where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from orders where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from menu_item where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from venue where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'events', 'Events')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )
        await conn.execute(
            text(
                """
                insert into menu_item
                  (tenant_id, venue_id, pos_id, name, price, currency)
                values
                  (:tenant_id, :venue_id, 'p-1', 'Плов', '2900.00', 'KZT')
                """
            ),
            {"tenant_id": TENANT_ID, "venue_id": VENUE_ID},
        )


@pytest.fixture
async def events_world(engine: AsyncEngine) -> AsyncIterator[tuple[OrderService, OrderEventBus, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    bus = OrderEventBus()
    service = OrderService(
        engine=engine,
        cart=CartService(engine),
        pos=FakePos(),
        queue=InMemoryPosRetryQueue(),
        events=bus,
    )
    try:
        yield service, bus, engine
    finally:
        await _cleanup(engine)


async def test_create_and_kitchen_status_publish_events(
    events_world: tuple[OrderService, OrderEventBus, AsyncEngine],
) -> None:
    service, bus, engine = events_world
    request = CreateOrderRequest(
        client_order_id="event-tap",
        venue_id=VENUE_ID,
        cart=CartRequest(lines=[CartLineRequest(pos_id="p-1", quantity=1)]),
    )

    order = await service.create(TENANT_ID, request)
    created_events = await _collect(bus, 0, 2)
    assert [event.type for event in created_events] == ["order.created", "order.status"]
    assert created_events[0].order_id == order.id
    assert created_events[1].status == "accepted"

    await service.set_status(TENANT_ID, order.id, "cancelled")
    status_events = await _collect(bus, 2, 1)
    assert status_events[0].type == "order.status"
    assert status_events[0].status == "cancelled"

    async with tenant_transaction(engine, TENANT_ID) as conn:
        status = (
            await conn.execute(text("select status from orders where id = :id"), {"id": order.id})
        ).scalar_one()
    assert status == "cancelled"
