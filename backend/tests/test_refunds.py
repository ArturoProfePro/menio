"""E-08: возвраты отдельной записью ledger."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from app.payments.ledger import LedgerEntryInput, LedgerEntryType, LedgerService
from app.payments.refunds import RefundError, RefundService
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("f4000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("f4000000-0000-4000-8000-000000000002")
PAYMENT_ID = uuid.UUID("f4000000-0000-4000-8000-000000000011")
ORDER_ID = uuid.UUID("f4000000-0000-4000-8000-000000000021")


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from ledger_entry where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from payment where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from orders where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from venue where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'refunds', 'Refunds')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )
        await conn.execute(
            text(
                """
                insert into orders
                  (id, tenant_id, venue_id, client_order_id, status, total, currency)
                values
                  (:id, :tenant_id, :venue_id, 'refund-order', 'accepted', '100.00', 'KZT')
                """
            ),
            {"id": ORDER_ID, "tenant_id": TENANT_ID, "venue_id": VENUE_ID},
        )
        await conn.execute(
            text(
                """
                insert into payment
                  (id, tenant_id, order_id, provider, external_id, amount, currency, status)
                values
                  (:id, :tenant_id, :order_id, 'fake', 'pay-1', '100.00', 'KZT', 'paid')
                """
            ),
            {"id": PAYMENT_ID, "tenant_id": TENANT_ID, "order_id": ORDER_ID},
        )


async def _credit(engine: AsyncEngine) -> None:
    await LedgerService(engine).append(
        TENANT_ID,
        LedgerEntryInput(
            entry_type=LedgerEntryType.CREDIT,
            amount=Decimal("100.00"),
            currency="KZT",
            payment_id=PAYMENT_ID,
            order_id=ORDER_ID,
        ),
    )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[RefundService, LedgerService, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield RefundService(engine), LedgerService(engine), engine
    finally:
        await _cleanup(engine)


async def test_refund_is_separate_entry_and_links_payment(
    world: tuple[RefundService, LedgerService, AsyncEngine],
) -> None:
    refunds, ledger, engine = world
    await _credit(engine)

    refund = await refunds.refund(TENANT_ID, PAYMENT_ID, Decimal("40.00"), "KZT")

    assert refund.entry_type == "refund"
    assert refund.payment_id == PAYMENT_ID
    assert refund.order_id == ORDER_ID
    assert await ledger.balance(TENANT_ID, "KZT") == Decimal("60.00")

    entries = await ledger.entries(TENANT_ID, "KZT")
    assert sorted(entry.entry_type for entry in entries) == ["credit", "refund"]


async def test_repeat_refund_is_rejected(
    world: tuple[RefundService, LedgerService, AsyncEngine],
) -> None:
    refunds, _, engine = world
    await _credit(engine)
    await refunds.refund(TENANT_ID, PAYMENT_ID, Decimal("40.00"), "KZT")

    with pytest.raises(RefundError) as exc:
        await refunds.refund(TENANT_ID, PAYMENT_ID, Decimal("10.00"), "KZT")
    assert exc.value.reason == "already_refunded"


async def test_refund_cannot_exceed_paid_or_change_currency(
    world: tuple[RefundService, LedgerService, AsyncEngine],
) -> None:
    refunds, _, engine = world
    await _credit(engine)

    with pytest.raises(RefundError) as too_much:
        await refunds.refund(TENANT_ID, PAYMENT_ID, Decimal("101.00"), "KZT")
    assert too_much.value.reason == "amount_exceeds_paid"

    with pytest.raises(RefundError) as currency:
        await refunds.refund(TENANT_ID, PAYMENT_ID, Decimal("10.00"), "USD")
    assert currency.value.reason == "currency_mismatch"
