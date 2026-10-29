"""A-09: аудит изменений и append-only audit_log."""

from __future__ import annotations

import uuid

import pytest
from app.core.audit import AuditEvent, audited_change, record
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection

TENANT_A = uuid.UUID("c3000000-0000-4000-8000-000000000001")
TENANT_B = uuid.UUID("c3000000-0000-4000-8000-000000000002")
VENUE_A = uuid.UUID("c3000000-0000-4000-8000-000000000011")
MENU_A = uuid.UUID("c3000000-0000-4000-8000-000000000021")


async def _seed(conn: AsyncConnection) -> None:
    for tenant_id, slug in ((TENANT_A, "audit-alpha"), (TENANT_B, "audit-beta")):
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
            {"id": tenant_id, "slug": slug, "name": slug.title()},
        )
    await conn.execute(
        text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'A')"),
        {"id": VENUE_A, "tenant_id": TENANT_A},
    )
    await conn.execute(
        text(
            """
            insert into menu_item
              (id, tenant_id, venue_id, pos_id, name, price)
            values
              (:id, :tenant_id, :venue_id, 'audit-1', 'Плов', 1000.00)
            """
        ),
        {"id": MENU_A, "tenant_id": TENANT_A, "venue_id": VENUE_A},
    )


async def _act_as_app(conn: AsyncConnection, tenant_id: uuid.UUID | None = None) -> None:
    await conn.execute(text("set role menio_app"))
    if tenant_id is not None:
        await conn.execute(
            text("select set_config('app.tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )


async def test_record_creates_entry_for_menu_order_theme(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    for entity, action in (
        ("menu_item", "update"),
        ("orders", "create"),
        ("theme", "publish"),
    ):
        await record(
            conn,
            AuditEvent(
                tenant_id=TENANT_A,
                action=action,
                entity=entity,
                entity_id=str(uuid.uuid4()),
                payload={"source": "test"},
            ),
        )

    rows = (await conn.execute(text("select action, entity from audit_log order by entity"))).all()

    assert [(row.action, row.entity) for row in rows] == [
        ("update", "menu_item"),
        ("create", "orders"),
        ("publish", "theme"),
    ]


async def test_audited_change_records_after_successful_change(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    async with audited_change(
        conn,
        AuditEvent(
            tenant_id=TENANT_A,
            action="update",
            entity="menu_item",
            entity_id=str(MENU_A),
            payload={"price": "1200.00"},
        ),
    ):
        await conn.execute(
            text("update menu_item set price = 1200.00 where id = :id"),
            {"id": MENU_A},
        )

    row = (
        await conn.execute(text("select action, entity, entity_id from audit_log where entity = 'menu_item'"))
    ).one()
    assert (row.action, row.entity, row.entity_id) == ("update", "menu_item", str(MENU_A))


async def test_audit_log_update_and_delete_are_forbidden_even_for_owner(
    conn: AsyncConnection,
) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)
    await record(
        conn,
        AuditEvent(tenant_id=TENANT_A, action="create", entity="theme", entity_id="1"),
    )

    # Владелец таблицы (superuser) тоже не может изменить/удалить запись.
    await conn.execute(text("reset role"))
    for statement in (
        "update audit_log set action = 'tampered'",
        "delete from audit_log",
    ):
        savepoint = await conn.begin_nested()
        with pytest.raises(DBAPIError):
            await conn.execute(text(statement))
        await savepoint.rollback()

    count = (await conn.execute(text("select count(*) from audit_log"))).scalar_one()
    assert count == 1


async def test_record_without_context_is_rejected(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn)

    savepoint = await conn.begin_nested()
    with pytest.raises(DBAPIError):
        await record(
            conn,
            AuditEvent(tenant_id=TENANT_A, action="create", entity="theme", entity_id="1"),
        )
    await savepoint.rollback()


async def test_record_with_foreign_tenant_is_rejected(conn: AsyncConnection) -> None:
    await _seed(conn)
    await _act_as_app(conn, TENANT_A)

    savepoint = await conn.begin_nested()
    with pytest.raises(DBAPIError):
        await record(
            conn,
            AuditEvent(tenant_id=TENANT_B, action="create", entity="theme", entity_id="1"),
        )
    await savepoint.rollback()
