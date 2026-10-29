"""A-08: seed демо-тенанта и идемпотентность."""

from __future__ import annotations

import uuid

import pytest
from app.core.tenancy.context import tenant_transaction
from app.scripts.seed import DEMO_TENANT_ID, SeedResult, seed_demo
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

OTHER_TENANT = uuid.UUID("b2000000-0000-4000-8000-000000000001")


async def _cleanup(engine: AsyncEngine, tenant_id: uuid.UUID = DEMO_TENANT_ID) -> None:
    params = {"tenant_id": tenant_id}
    async with engine.begin() as conn:
        for table in ("theme", "menu_item", "menu_category", "dining_table", "venue", "staff"):
            await conn.execute(
                text(f"delete from {table} where tenant_id = :tenant_id"),
                params,
            )
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _counts(engine: AsyncEngine, tenant_id: uuid.UUID) -> dict[str, int]:
    async with tenant_transaction(engine, tenant_id) as conn:
        result = {}
        for table in ("tenant", "venue", "dining_table", "menu_category", "menu_item", "theme"):
            result[table] = (await conn.execute(text(f"select count(*) from {table}"))).scalar_one()
    return result


@pytest.fixture
async def clean_demo(engine: AsyncEngine) -> None:
    await _cleanup(engine)
    try:
        yield
    finally:
        await _cleanup(engine)


async def test_seed_creates_demo_world_and_is_idempotent(
    engine: AsyncEngine,
    clean_demo: None,
) -> None:
    first = await seed_demo(engine)
    second = await seed_demo(engine)

    expected = SeedResult(tenants=1, venues=1, tables=20, categories=4, dishes=40, themes=2)
    assert first == expected
    assert second == expected

    counts = await _counts(engine, DEMO_TENANT_ID)
    assert counts == {
        "tenant": 1,
        "venue": 1,
        "dining_table": 20,
        "menu_category": 4,
        "menu_item": 40,
        "theme": 2,
    }

    async with tenant_transaction(engine, DEMO_TENANT_ID) as conn:
        labels = (await conn.execute(text("select label from dining_table"))).scalars().all()
        dish_names = (await conn.execute(text("select name from menu_item"))).scalars().all()
        versions = (await conn.execute(text("select version from theme order by version"))).scalars().all()

    assert sorted(labels, key=int) == [str(index) for index in range(1, 21)]
    assert len(set(dish_names)) == 40
    assert versions == [1, 2]


async def test_seed_is_invisible_to_another_tenant(
    engine: AsyncEngine,
    clean_demo: None,
) -> None:
    await seed_demo(engine)

    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'seed-other', 'Other')"),
            {"id": OTHER_TENANT},
        )
    try:
        demo = await _counts(engine, DEMO_TENANT_ID)
        other = await _counts(engine, OTHER_TENANT)
    finally:
        await _cleanup(engine, OTHER_TENANT)

    assert demo["dining_table"] == 20
    assert demo["menu_item"] == 40
    assert other["dining_table"] == 0
    assert other["menu_item"] == 0
    assert other["tenant"] == 1  # видит только свою строку tenant
