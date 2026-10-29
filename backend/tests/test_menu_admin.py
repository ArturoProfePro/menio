"""D-04: управление меню из кабинета."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from app.core.tenancy.context import tenant_transaction
from app.menu import MenuSyncService
from app.menu.admin import MenuAdminService, MenuItemNotFound, MenuItemPatch
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("d9000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("d9000000-0000-4000-8000-000000000011")


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        # audit_log append-only; для тестового cleanup отключаем триггеры.
        await conn.execute(text("set local session_replication_role = replica"))
        await conn.execute(text("delete from audit_log where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from menu_item where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from venue where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'menu-admin', 'Menu Admin')"),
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
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[MenuAdminService, MenuSyncService, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield MenuAdminService(engine), MenuSyncService(engine), engine
    finally:
        await _cleanup(engine)


async def test_price_change_is_visible_to_guest_immediately(
    world: tuple[MenuAdminService, MenuSyncService, AsyncEngine],
) -> None:
    admin, menu, _ = world

    await admin.update_item(TENANT_ID, VENUE_ID, "p-1", MenuItemPatch(price=Decimal("3100.00")))
    public = await menu.get_public_menu(TENANT_ID, VENUE_ID)

    assert public[0].price == Decimal("3100.00")


async def test_stop_list_and_hide_remove_item_from_guest(
    world: tuple[MenuAdminService, MenuSyncService, AsyncEngine],
) -> None:
    admin, menu, _ = world

    await admin.update_item(TENANT_ID, VENUE_ID, "p-1", MenuItemPatch(is_stop_list=True))
    assert await menu.is_item_orderable(TENANT_ID, VENUE_ID, "p-1") is False
    assert await menu.get_public_menu(TENANT_ID, VENUE_ID) == ()

    await admin.update_item(
        TENANT_ID,
        VENUE_ID,
        "p-1",
        MenuItemPatch(is_stop_list=False, is_active=False),
    )
    assert await menu.get_public_menu(TENANT_ID, VENUE_ID) == ()


async def test_each_update_is_audited_and_missing_item_is_404(
    world: tuple[MenuAdminService, MenuSyncService, AsyncEngine],
) -> None:
    admin, _, engine = world

    await admin.update_item(TENANT_ID, VENUE_ID, "p-1", MenuItemPatch(price=Decimal("3000.00")))
    await admin.update_item(TENANT_ID, VENUE_ID, "p-1", MenuItemPatch(is_stop_list=True))
    await admin.update_item(TENANT_ID, VENUE_ID, "p-1", MenuItemPatch(is_active=False))

    async with tenant_transaction(engine, TENANT_ID) as conn:
        count = (await conn.execute(text("select count(*) from audit_log"))).scalar_one()
    assert count == 3

    with pytest.raises(MenuItemNotFound):
        await admin.update_item(TENANT_ID, VENUE_ID, "missing", MenuItemPatch(is_active=False))
