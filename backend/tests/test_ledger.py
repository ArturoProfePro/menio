"""E-04: ledger append-only и производный баланс."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from app.core.tenancy.context import tenant_transaction
from app.payments.ledger import LedgerEntryInput, LedgerEntryType, LedgerService
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

TENANT_ID = uuid.UUID("f0000000-0000-4000-8000-000000000001")


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from ledger_entry where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'ledger', 'Ledger')"),
            {"id": TENANT_ID},
        )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[LedgerService, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield LedgerService(engine), engine
    finally:
        await _cleanup(engine)


async def test_balance_is_derived_from_ledger(world: tuple[LedgerService, AsyncEngine]) -> None:
    service, _ = world

    await service.append(
        TENANT_ID,
        LedgerEntryInput(entry_type=LedgerEntryType.CREDIT, amount=Decimal("100.00"), currency="KZT"),
    )
    await service.append(
        TENANT_ID, LedgerEntryInput(entry_type=LedgerEntryType.DEBIT, amount=Decimal("30.00"), currency="KZT")
    )
    await service.append(
        TENANT_ID,
        LedgerEntryInput(entry_type=LedgerEntryType.CREDIT, amount=Decimal("20.00"), currency="KZT"),
    )

    assert await service.balance(TENANT_ID, "KZT") == Decimal("90.00")
    entries = await service.entries(TENANT_ID, "KZT")
    assert len(entries) == 3
    assert sum(
        (entry.amount if entry.entry_type == "credit" else -entry.amount for entry in entries),
        Decimal("0"),
    ) == Decimal("90.00")


async def test_balance_field_does_not_exist(world: tuple[LedgerService, AsyncEngine]) -> None:
    _, engine = world
    async with engine.connect() as conn:
        columns = (
            (
                await conn.execute(
                    text(
                        """
                    select column_name from information_schema.columns
                    where table_schema = 'public' and table_name = 'ledger_entry'
                    """
                    )
                )
            )
            .scalars()
            .all()
        )

    assert "balance" not in columns


async def test_ledger_cannot_be_updated_or_deleted(
    world: tuple[LedgerService, AsyncEngine],
    conn: AsyncConnection,
) -> None:
    service, _ = world
    await service.append(
        TENANT_ID,
        LedgerEntryInput(entry_type=LedgerEntryType.CREDIT, amount=Decimal("10.00"), currency="KZT"),
    )

    await conn.execute(text("set role menio_app"))
    await conn.execute(
        text("select set_config('app.tenant_id', :tenant_id, true)"),
        {"tenant_id": str(TENANT_ID)},
    )

    for statement in (
        "update ledger_entry set amount = 1",
        "delete from ledger_entry",
    ):
        savepoint = await conn.begin_nested()
        with pytest.raises(DBAPIError):
            await conn.execute(text(statement))
        await savepoint.rollback()

    async with tenant_transaction(world[1], TENANT_ID) as check:
        count = (await check.execute(text("select count(*) from ledger_entry"))).scalar_one()
    assert count == 1
