"""Тесты изоляции тенантов на уровне БД.

Это главный тест M1: если он зелёный, «забыли set_config» не может молча отдать
чужие данные — политика возвращает 0 строк.
"""

import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection

TENANT_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
TENANT_B = uuid.UUID("22222222-2222-2222-2222-222222222222")

DOMAIN_TABLES = {
    "venue",
    "dining_table",
    "staff",
    "pos_connection",
    "menu_category",
    "menu_item",
    "orders",
    "order_item",
    "payment",
    "ledger_entry",
    "processed_event",
    "audit_log",
    "theme",
}


async def _seed(conn: AsyncConnection) -> None:
    for tenant_id, slug in ((TENANT_A, "alpha"), (TENANT_B, "beta")):
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
            {"id": tenant_id, "slug": slug, "name": slug.title()},
        )
        await conn.execute(
            text("insert into venue (tenant_id, name) values (:tenant_id, :name)"),
            {"tenant_id": tenant_id, "name": f"{slug}-venue"},
        )
        await conn.execute(
            text(
                """
                insert into menu_item (tenant_id, venue_id, pos_id, name, price)
                select :tenant_id, v.id, 'p1', 'Плов', 1200.00
                from venue v where v.tenant_id = :tenant_id
                """
            ),
            {"tenant_id": tenant_id},
        )
        await conn.execute(
            text(
                """
                insert into orders (tenant_id, venue_id, client_order_id, total)
                select :tenant_id, v.id, 'client-1', 1200.00
                from venue v where v.tenant_id = :tenant_id
                """
            ),
            {"tenant_id": tenant_id},
        )


async def _act_as_app(conn: AsyncConnection, tenant_id: uuid.UUID | None = None) -> None:
    await conn.execute(text("set role menio_app"))
    if tenant_id is not None:
        await conn.execute(
            text("select set_config('app.tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )


async def _scalar(conn: AsyncConnection, sql: str, params: dict[str, Any] | None = None) -> Any:
    result = await conn.execute(text(sql), params or {})
    return result.scalar_one()


async def test_every_domain_table_forces_rls(conn: AsyncConnection) -> None:
    rows = await conn.execute(
        text(
            """
            select c.relname, c.relrowsecurity, c.relforcerowsecurity
            from pg_class c
            join pg_namespace n on n.oid = c.relnamespace
            where n.nspname = 'public' and c.relkind = 'r'
            """
        )
    )
    flags = {name: (rls, forced) for name, rls, forced in rows}

    missing = sorted(DOMAIN_TABLES - flags.keys())
    assert not missing, f"нет таблиц: {missing}"

    for table in sorted(DOMAIN_TABLES | {"tenant"}):
        rls, forced = flags[table]
        assert rls, f"{table}: RLS не включён"
        assert forced, f"{table}: нет FORCE ROW LEVEL SECURITY"


async def test_every_domain_table_has_tenant_id(conn: AsyncConnection) -> None:
    rows = await conn.execute(
        text(
            """
            select table_name, is_nullable
            from information_schema.columns
            where table_schema = 'public'
              and column_name = 'tenant_id'
              and table_name = any(:tables)
            """
        ),
        {"tables": sorted(DOMAIN_TABLES)},
    )
    found = {name: nullable for name, nullable in rows}

    assert sorted(found) == sorted(DOMAIN_TABLES)
    not_null = [t for t, nullable in found.items() if nullable != "NO"]
    assert not not_null, f"tenant_id nullable: {not_null}"


async def test_app_role_cannot_bypass_rls(conn: AsyncConnection) -> None:
    row = (
        await conn.execute(text("select rolsuper, rolbypassrls from pg_roles where rolname = 'menio_app'"))
    ).one()

    assert row.rolsuper is False
    assert row.rolbypassrls is False


async def test_without_context_returns_zero_rows(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn)

    for table in ("tenant", "venue", "menu_item", "orders"):
        assert await _scalar(conn, f"select count(*) from {table}") == 0, table


async def test_context_sees_only_own_tenant(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    assert await _scalar(conn, "select count(*) from menu_item") == 1
    assert await _scalar(conn, "select count(*) from orders") == 1

    tenant_ids = (await conn.execute(text("select tenant_id from menu_item"))).scalars().all()
    assert tenant_ids == [TENANT_A]


async def test_insert_with_foreign_tenant_is_rejected(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    savepoint = await conn.begin_nested()
    with pytest.raises(DBAPIError):
        await conn.execute(
            text("insert into venue (tenant_id, name) values (:tenant_id, 'чужой')"),
            {"tenant_id": TENANT_B},
        )
    await savepoint.rollback()


async def test_update_of_foreign_tenant_affects_nothing(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    result = await conn.execute(
        text("update menu_item set price = 1 where tenant_id = :tenant_id"),
        {"tenant_id": TENANT_B},
    )

    assert result.rowcount == 0


async def test_ledger_and_audit_are_append_only(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    for table in ("ledger_entry", "audit_log"):
        savepoint = await conn.begin_nested()
        with pytest.raises(DBAPIError):
            await conn.execute(text(f"update {table} set tenant_id = tenant_id"))
        await savepoint.rollback()

    # Вставка при этом разрешена.
    await conn.execute(
        text(
            """
            insert into ledger_entry (tenant_id, entry_type, amount, currency)
            values (:tenant_id, 'credit', 1200.00, 'KZT')
            """
        ),
        {"tenant_id": TENANT_A},
    )
    assert await _scalar(conn, "select count(*) from ledger_entry") == 1
