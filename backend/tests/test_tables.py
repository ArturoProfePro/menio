"""A-10: столы заведения — схема, RLS и уникальность label."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection

TENANT_A = uuid.UUID("a1000000-0000-4000-8000-000000000001")
TENANT_B = uuid.UUID("a1000000-0000-4000-8000-000000000002")
VENUE_A = uuid.UUID("a1000000-0000-4000-8000-000000000011")
VENUE_B = uuid.UUID("a1000000-0000-4000-8000-000000000012")


async def _seed(conn: AsyncConnection) -> None:
    for tenant_id, venue_id, slug in (
        (TENANT_A, VENUE_A, "table-alpha"),
        (TENANT_B, VENUE_B, "table-beta"),
    ):
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
            {"id": tenant_id, "slug": slug, "name": slug.title()},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, :name)"),
            {"id": venue_id, "tenant_id": tenant_id, "name": f"{slug}-venue"},
        )


async def _act_as_app(conn: AsyncConnection, tenant_id: uuid.UUID | None = None) -> None:
    await conn.execute(text("set role menio_app"))
    if tenant_id is not None:
        await conn.execute(
            text("select set_config('app.tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )


async def test_dining_table_schema_has_tenant_and_force_rls(conn: AsyncConnection) -> None:
    row = (
        await conn.execute(
            text(
                """
                select c.relrowsecurity, c.relforcerowsecurity
                from pg_class c
                join pg_namespace n on n.oid = c.relnamespace
                where n.nspname = 'public' and c.relname = 'dining_table'
                """
            )
        )
    ).one()
    assert row.relrowsecurity is True
    assert row.relforcerowsecurity is True

    policy = (
        (
            await conn.execute(
                text(
                    """
                select polname
                from pg_policy p
                join pg_class c on c.oid = p.polrelid
                where c.relname = 'dining_table'
                """
                )
            )
        )
        .scalars()
        .all()
    )
    assert "tenant_isolation" in policy

    nullable = (
        await conn.execute(
            text(
                """
                select is_nullable
                from information_schema.columns
                where table_schema = 'public'
                  and table_name = 'dining_table'
                  and column_name = 'tenant_id'
                """
            )
        )
    ).scalar_one()
    assert nullable == "NO"


async def test_without_context_dining_table_returns_zero_rows(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn)

    count = (await conn.execute(text("select count(*) from dining_table"))).scalar_one()
    assert count == 0


async def test_tenant_context_sees_only_own_tables(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    await conn.execute(
        text(
            """
            insert into dining_table (tenant_id, venue_id, label, seats)
            values (:tenant_id, :venue_id, '1', 4)
            """
        ),
        {"tenant_id": TENANT_A, "venue_id": VENUE_A},
    )

    rows = (await conn.execute(text("select tenant_id, label from dining_table"))).mappings().all()
    assert [(row["tenant_id"], row["label"]) for row in rows] == [(TENANT_A, "1")]


async def test_insert_foreign_tenant_is_rejected(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    savepoint = await conn.begin_nested()
    with pytest.raises(DBAPIError):
        await conn.execute(
            text(
                """
                insert into dining_table (tenant_id, venue_id, label)
                values (:tenant_id, :venue_id, '2')
                """
            ),
            {"tenant_id": TENANT_B, "venue_id": VENUE_B},
        )
    await savepoint.rollback()


async def test_label_is_unique_per_venue(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    await conn.execute(
        text(
            """
            insert into dining_table (tenant_id, venue_id, label)
            values (:tenant_id, :venue_id, '1')
            """
        ),
        {"tenant_id": TENANT_A, "venue_id": VENUE_A},
    )

    savepoint = await conn.begin_nested()
    with pytest.raises(DBAPIError):
        await conn.execute(
            text(
                """
                insert into dining_table (tenant_id, venue_id, label)
                values (:tenant_id, :venue_id, '1')
                """
            ),
            {"tenant_id": TENANT_A, "venue_id": VENUE_A},
        )
    await savepoint.rollback()


async def test_seats_must_be_positive(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    savepoint = await conn.begin_nested()
    with pytest.raises(DBAPIError):
        await conn.execute(
            text(
                """
                insert into dining_table (tenant_id, venue_id, label, seats)
                values (:tenant_id, :venue_id, '1', 0)
                """
            ),
            {"tenant_id": TENANT_A, "venue_id": VENUE_A},
        )
    await savepoint.rollback()
