"""PERF-01: кэш меню — попадание, инвалидация, деградация без Redis."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from app.core.tenancy.context import tenant_transaction
from app.menu.cache import MenuCache
from app.menu.catalog import PublicCatalogService
from app.menu.repository import MenuRepository
from app.menu.sync import MenuSyncService
from app.pos.dto import PosCapabilities, PosMenu, PosOrder, PosOrderResult, PosOrderStatus, StopListUpdate
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("d4000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("d4000000-0000-4000-8000-000000000011")
SLUG = "cache-alpha"


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.data[key] = value

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)


class BrokenRedis:
    async def get(self, key: str) -> str | None:
        raise RuntimeError("redis is down")

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        raise RuntimeError("redis is down")

    async def delete(self, key: str) -> None:
        raise RuntimeError("redis is down")


class EmptyPos:
    capabilities = PosCapabilities(ordering=True)

    async def pull_menu(self) -> PosMenu:
        return PosMenu()

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        raise NotImplementedError

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        raise NotImplementedError

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        raise NotImplementedError


async def _cleanup(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("delete from menu_item where tenant_id = :t"), {"t": TENANT_ID})
        await conn.execute(text("delete from venue where tenant_id = :t"), {"t": TENANT_ID})
        await conn.execute(text("delete from tenant where id = :t"), {"t": TENANT_ID})


async def _seed(engine: AsyncEngine) -> None:
    await _cleanup(engine)
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, :slug, 'Cache Alpha')"),
            {"id": TENANT_ID, "slug": SLUG},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :t, 'Точка')"),
            {"id": VENUE_ID, "t": TENANT_ID},
        )
        await conn.execute(
            text(
                """
                insert into menu_item (tenant_id, venue_id, pos_id, name, price, currency)
                values (:t, :v, 'c-1', 'Плов', 1500.00, 'KZT')
                """
            ),
            {"t": TENANT_ID, "v": VENUE_ID},
        )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[PublicCatalogService, FakeRedis]]:
    await _seed(engine)
    redis = FakeRedis()
    try:
        yield PublicCatalogService(engine, MenuCache(redis)), redis  # type: ignore[arg-type]
    finally:
        await _cleanup(engine)


async def test_second_request_does_not_touch_db(
    world: tuple[PublicCatalogService, FakeRedis], monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _redis = world
    calls = {"n": 0}
    original = MenuRepository.public_items

    async def counted(self: MenuRepository, conn: Any, venue_id: uuid.UUID) -> Any:
        calls["n"] += 1
        return await original(self, conn, venue_id)

    monkeypatch.setattr(MenuRepository, "public_items", counted)

    first = await service.menu(SLUG)
    second = await service.menu(SLUG)

    assert calls["n"] == 1, "второй показ меню должен браться из кэша"
    assert [i.pos_id for i in first.items] == [i.pos_id for i in second.items]
    assert second.items[0].price == first.items[0].price


async def test_sync_invalidates_cache(engine: AsyncEngine) -> None:
    await _seed(engine)
    redis = FakeRedis()
    cache = MenuCache(redis)  # type: ignore[arg-type]
    service = PublicCatalogService(engine, cache)

    await service.menu(SLUG)
    menu_key = f"menio:menu:{TENANT_ID}"
    assert menu_key in redis.data, "после первого запроса кэш меню должен быть заполнен"

    await MenuSyncService(engine, cache).sync(TENANT_ID, VENUE_ID, EmptyPos())  # type: ignore[arg-type]

    assert menu_key not in redis.data, "синк меню обязан сбросить кэш"
    await _cleanup(engine)


async def test_broken_redis_falls_back_to_db(engine: AsyncEngine) -> None:
    await _seed(engine)
    service = PublicCatalogService(engine, MenuCache(BrokenRedis()))  # type: ignore[arg-type]

    view = await service.menu(SLUG)

    assert [item.name for item in view.items] == ["Плов"]
    await _cleanup(engine)


async def test_no_cache_configured_works(engine: AsyncEngine) -> None:
    await _seed(engine)
    service = PublicCatalogService(engine)

    view = await service.menu(SLUG)

    assert len(view.items) == 1
    await _cleanup(engine)


async def test_cache_respects_rls_after_invalidation(engine: AsyncEngine) -> None:
    """После сброса кэша данные всё равно читаются под контекстом тенанта."""

    await _seed(engine)
    cache = MenuCache(FakeRedis())  # type: ignore[arg-type]
    service = PublicCatalogService(engine, cache)

    await service.menu(SLUG)
    await cache.invalidate(TENANT_ID)

    async with tenant_transaction(engine, TENANT_ID) as conn:
        count = (await conn.execute(text("select count(*) from menu_item"))).scalar_one()
    assert count == 1
    await _cleanup(engine)
