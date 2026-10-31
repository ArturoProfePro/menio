"""C-06: идемпотентный заказ, POS и очередь повтора."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal

import pytest
from app.core.tenancy.context import tenant_transaction
from app.ordering.cart import CartItemUnavailable, CartLineRequest, CartRequest, CartService
from app.ordering.queue import InMemoryPosRetryQueue
from app.ordering.schemas import CreateOrderRequest
from app.ordering.service import OrderNotFound, OrderService, VenueNotFound
from app.pos.dto import (
    PosCapabilities,
    PosMenu,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListUpdate,
)
from app.pos.poster import PosUnavailable
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("f6000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("f6000000-0000-4000-8000-000000000011")
OTHER_TENANT = uuid.UUID("f6000000-0000-4000-8000-000000000002")
OTHER_VENUE = uuid.UUID("f6000000-0000-4000-8000-000000000012")


class FakePos:
    capabilities = PosCapabilities(ordering=True)

    def __init__(self) -> None:
        self.fail = False
        self.calls = 0
        self.seen: list[PosOrder] = []

    async def pull_menu(self) -> PosMenu:
        raise NotImplementedError

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        self.calls += 1
        self.seen.append(order)
        if self.fail:
            raise PosUnavailable("POS down", client_order_id=order.client_order_id)
        return PosOrderResult(pos_order_id=f"pos-{self.calls}", status="accepted")

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        raise NotImplementedError

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        raise NotImplementedError


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"a": TENANT_ID, "b": OTHER_TENANT}
    async with engine.begin() as conn:
        await conn.execute(text("delete from order_item where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from orders where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from menu_item where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from venue where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from tenant where id in (:a, :b)"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        for tenant_id, venue_id, slug in (
            (TENANT_ID, VENUE_ID, "orders-alpha"),
            (OTHER_TENANT, OTHER_VENUE, "orders-beta"),
        ):
            await conn.execute(
                text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
                {"id": tenant_id, "slug": slug, "name": slug.title()},
            )
            await conn.execute(
                text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
                {"id": venue_id, "tenant_id": tenant_id},
            )
        for pos_id, name, price, stop in (
            ("p-1", "Плов", "2900.00", False),
            ("p-stop", "Стоп", "1000.00", True),
        ):
            await conn.execute(
                text(
                    """
                    insert into menu_item
                      (tenant_id, venue_id, pos_id, name, price, currency,
                       is_stop_list, is_active)
                    values
                      (:tenant_id, :venue_id, :pos_id, :name, :price, 'KZT',
                       :stop, true)
                    """
                ),
                {
                    "tenant_id": TENANT_ID,
                    "venue_id": VENUE_ID,
                    "pos_id": pos_id,
                    "name": name,
                    "price": price,
                    "stop": stop,
                },
            )


def _request(
    client_order_id: str = "tap-1",
    *,
    venue_id: uuid.UUID = VENUE_ID,
    pos_id: str = "p-1",
    quantity: int = 2,
) -> CreateOrderRequest:
    return CreateOrderRequest(
        client_order_id=client_order_id,
        venue_id=venue_id,
        table_label="7",
        cart=CartRequest(
            lines=[
                CartLineRequest(
                    pos_id=pos_id,
                    quantity=quantity,
                    client_unit_price=Decimal("1.00"),
                )
            ]
        ),
    )


@dataclass
class World:
    service: OrderService
    pos: FakePos
    queue: InMemoryPosRetryQueue
    engine: AsyncEngine


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[World]:
    await _cleanup(engine)
    await _seed(engine)
    pos = FakePos()
    queue = InMemoryPosRetryQueue()
    service = OrderService(
        engine=engine,
        cart=CartService(engine),
        pos=pos,
        queue=queue,
    )
    try:
        yield World(service=service, pos=pos, queue=queue, engine=engine)
    finally:
        await _cleanup(engine)


async def _counts(engine: AsyncEngine) -> tuple[int, int]:
    async with tenant_transaction(engine, TENANT_ID) as conn:
        orders = (await conn.execute(text("select count(*) from orders"))).scalar_one()
        items = (await conn.execute(text("select count(*) from order_item"))).scalar_one()
    return orders, items


async def test_double_tap_creates_one_order_and_one_pos_push(world: World) -> None:
    first = await world.service.create(TENANT_ID, _request())
    second = await world.service.create(TENANT_ID, _request())

    assert first.id == second.id
    assert first.total == Decimal("5800.00")
    assert first.status == "accepted"
    assert first.pos_order_id == "pos-1"
    assert world.pos.calls == 1
    assert await _counts(world.engine) == (1, 1)


async def test_pos_failure_keeps_order_and_retry_succeeds(world: World) -> None:
    world.pos.fail = True

    order = await world.service.create(TENANT_ID, _request("tap-retry"))

    assert order.status == "pos_unavailable"
    assert await _counts(world.engine) == (1, 1)
    assert len(world.queue) == 1

    world.pos.fail = False
    processed = await world.service.drain()

    assert processed == 1
    retried = await world.service.get(TENANT_ID, order.id)
    assert retried.status == "accepted"
    assert retried.pos_order_id == "pos-2"
    assert len(world.queue) == 0
    assert world.pos.calls == 2


async def test_foreign_venue_is_not_found(world: World) -> None:
    with pytest.raises(VenueNotFound):
        await world.service.create(TENANT_ID, _request(venue_id=OTHER_VENUE))


async def test_stop_list_item_is_rejected(world: World) -> None:
    with pytest.raises(CartItemUnavailable):
        await world.service.create(TENANT_ID, _request(pos_id="p-stop"))


async def test_get_missing_order_raises(world: World) -> None:
    with pytest.raises(OrderNotFound):
        await world.service.get(TENANT_ID, uuid.uuid4())


async def test_customer_name_reaches_order_and_pos(world: World) -> None:
    """Додо-паттерн: гость представляется, имя видно на кухне и в POS."""

    request = _request("tap-name")
    request = request.model_copy(update={"customer_name": "Алия"})

    order = await world.service.create(TENANT_ID, request)

    assert order.customer_name == "Алия"
    assert world.pos.seen[0].customer_name == "Алия"


async def test_customer_name_is_optional(world: World) -> None:
    order = await world.service.create(TENANT_ID, _request("tap-anon"))

    assert order.customer_name is None
