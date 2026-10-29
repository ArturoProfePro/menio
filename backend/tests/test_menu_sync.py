"""B-05: синк меню, цена для гостя, стоп-лист, фото и НТИН."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import pytest
from app.core.tenancy.context import tenant_transaction
from app.menu import MenuSyncService
from app.pos import (
    PosCapabilities,
    PosMenu,
    PosMenuCategory,
    PosMenuItem,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListUpdate,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("d4000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("d4000000-0000-4000-8000-000000000011")


@dataclass
class World:
    engine: AsyncEngine
    service: MenuSyncService
    tenant_id: uuid.UUID
    venue_id: uuid.UUID


class FakePos:
    capabilities = PosCapabilities(ordering=True, stop_list=True, modifiers=True)

    def __init__(self, menu: PosMenu) -> None:
        self.menu = menu

    async def pull_menu(self) -> PosMenu:
        return self.menu

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        raise NotImplementedError

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        raise NotImplementedError

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        raise NotImplementedError


def _menu(
    *,
    price: str = "1000.00",
    stop: bool = False,
    ntin: str | None = "NTIN00000001",
    photo_key: str | None = "s3/menu/p-1.jpg",
    item_pos_id: str = "p-1",
    category_pos_id: str | None = "cat-1",
) -> PosMenu:
    return PosMenu(
        categories=(PosMenuCategory(pos_id="cat-1", name="Салаты", sort_order=1),),
        items=(
            PosMenuItem(
                pos_id=item_pos_id,
                category_pos_id=category_pos_id,
                name="Цезарь",
                description="Романо, курица, пармезан",
                price=price,
                currency="KZT",
                ntin=ntin,
                photo_key=photo_key,
                is_stop_list=stop,
            ),
        ),
    )


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        for table in ("menu_item", "menu_category", "venue"):
            await conn.execute(text(f"delete from {table} where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'menu-sync', 'Menu Sync')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[World]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield World(
            engine=engine,
            service=MenuSyncService(engine),
            tenant_id=TENANT_ID,
            venue_id=VENUE_ID,
        )
    finally:
        await _cleanup(engine)


async def _counts(world: World) -> tuple[int, int]:
    async with tenant_transaction(world.engine, world.tenant_id) as conn:
        categories = (await conn.execute(text("select count(*) from menu_category"))).scalar_one()
        items = (await conn.execute(text("select count(*) from menu_item"))).scalar_one()
    return categories, items


async def _menu_item_row(world: World, pos_id: str) -> Any:
    async with tenant_transaction(world.engine, world.tenant_id) as conn:
        return (
            (
                await conn.execute(
                    text(
                        """
                        select id, category_id, price, currency, ntin, photo_key,
                               is_stop_list, is_active
                        from menu_item
                        where venue_id = :venue_id and pos_id = :pos_id
                        """
                    ),
                    {"venue_id": world.venue_id, "pos_id": pos_id},
                )
            )
            .mappings()
            .one()
        )


async def test_repeated_sync_does_not_create_duplicates(world: World) -> None:
    first = await world.service.sync(world.tenant_id, world.venue_id, FakePos(_menu()))
    first_row = await _menu_item_row(world, "p-1")

    second = await world.service.sync(
        world.tenant_id,
        world.venue_id,
        FakePos(_menu(price="1100.00")),
    )
    second_row = await _menu_item_row(world, "p-1")

    assert first == second
    assert await _counts(world) == (1, 1)
    assert first_row["id"] == second_row["id"]
    assert second_row["price"] == Decimal("1100.00")


async def test_price_change_is_visible_to_guest_immediately(world: World) -> None:
    await world.service.sync(world.tenant_id, world.venue_id, FakePos(_menu(price="1000.00")))
    before = await world.service.get_public_menu(world.tenant_id, world.venue_id)
    assert before[0].price == Decimal("1000.00")

    await world.service.sync(world.tenant_id, world.venue_id, FakePos(_menu(price="1250.00")))
    after = await world.service.get_public_menu(world.tenant_id, world.venue_id)
    assert after[0].price == Decimal("1250.00")


async def test_stop_list_item_is_not_orderable_and_hidden_from_guest(world: World) -> None:
    await world.service.sync(world.tenant_id, world.venue_id, FakePos(_menu(stop=True)))

    assert await world.service.is_item_orderable(world.tenant_id, world.venue_id, "p-1") is False
    assert await world.service.get_public_menu(world.tenant_id, world.venue_id) == ()

    await world.service.sync(world.tenant_id, world.venue_id, FakePos(_menu(stop=False)))

    assert await world.service.is_item_orderable(world.tenant_id, world.venue_id, "p-1") is True
    assert len(await world.service.get_public_menu(world.tenant_id, world.venue_id)) == 1


async def test_photo_and_ntin_are_preserved_when_pos_omits_them(world: World) -> None:
    await world.service.sync(world.tenant_id, world.venue_id, FakePos(_menu()))
    await world.service.sync(
        world.tenant_id,
        world.venue_id,
        FakePos(_menu(price="1500.00", ntin=None, photo_key=None)),
    )

    row = await _menu_item_row(world, "p-1")
    assert row["price"] == Decimal("1500.00")
    assert row["ntin"] == "NTIN00000001"
    assert row["photo_key"] == "s3/menu/p-1.jpg"


async def test_import_without_ntin_does_not_fail(world: World) -> None:
    await world.service.sync(
        world.tenant_id,
        world.venue_id,
        FakePos(_menu(ntin=None, photo_key=None)),
    )

    row = await _menu_item_row(world, "p-1")
    assert row["ntin"] is None
    assert row["photo_key"] is None


async def test_unknown_category_does_not_break_import(world: World) -> None:
    await world.service.sync(
        world.tenant_id,
        world.venue_id,
        FakePos(_menu(category_pos_id="missing-category")),
    )

    row = await _menu_item_row(world, "p-1")
    assert row["category_id"] is None
    assert row["price"] == Decimal("1000.00")
