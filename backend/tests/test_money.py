"""E-06: деньги — дубль, подпись, возврат, параллельные вебхуки."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from app.core.tenancy.context import tenant_transaction
from app.payments.dto import (
    Invoice,
    InvoiceRequest,
    PaymentStatus,
    RefundRequest,
    RefundResult,
    WebhookEvent,
    WebhookRequest,
)
from app.payments.ledger import LedgerEntryInput, LedgerEntryType, LedgerService
from app.payments.webhooks import (
    InMemoryWebhookQueue,
    InvalidWebhookSignature,
    WebhookService,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("f2000000-0000-4000-8000-000000000001")
ORDER_ID = uuid.UUID("f2000000-0000-4000-8000-000000000011")

World = tuple[WebhookService, InMemoryWebhookQueue, LedgerService, AsyncEngine]


class FakeProvider:
    name = "fake"

    async def create_invoice(self, request: InvoiceRequest) -> Invoice:
        raise NotImplementedError

    async def handle_webhook(self, request: WebhookRequest) -> WebhookEvent:
        if request.signature != "valid":
            raise ValueError("bad signature")
        return WebhookEvent(
            external_id="evt-money-1",
            order_id=ORDER_ID,
            amount=Decimal("100.00"),
            currency="KZT",
            status=PaymentStatus.PAID,
            payload_hash="b" * 64,
        )

    async def refund(self, request: RefundRequest) -> RefundResult:
        raise NotImplementedError


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from processed_event where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from ledger_entry where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'money', 'Money')"),
            {"id": TENANT_ID},
        )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[World]:
    await _cleanup(engine)
    await _seed(engine)
    queue = InMemoryWebhookQueue()
    try:
        yield WebhookService(engine, queue), queue, LedgerService(engine), engine
    finally:
        await _cleanup(engine)


async def _append_credit(ledger: LedgerService) -> None:
    await ledger.append(
        TENANT_ID,
        LedgerEntryInput(
            entry_type=LedgerEntryType.CREDIT,
            amount=Decimal("100.00"),
            currency="KZT",
        ),
    )


async def test_double_webhook_does_not_change_balance(
    world: World,
) -> None:
    webhooks, queue, ledger, _ = world
    request = WebhookRequest(raw_body=b"{}", signature="valid")

    await webhooks.handle(TENANT_ID, FakeProvider(), request)
    await webhooks.handle(TENANT_ID, FakeProvider(), request)
    assert len(queue) == 1

    async def handler(tenant_id: uuid.UUID, event: WebhookEvent) -> None:
        await _append_credit(ledger)

    assert await webhooks.process_next(handler) is True
    assert await webhooks.process_next(handler) is False
    assert await ledger.balance(TENANT_ID, "KZT") == Decimal("100.00")


async def test_bad_signature_is_rejected_before_any_write(
    world: World,
) -> None:
    webhooks, queue, _, engine = world

    with pytest.raises(InvalidWebhookSignature):
        await webhooks.handle(
            TENANT_ID,
            FakeProvider(),
            WebhookRequest(raw_body=b"{}", signature="forged"),
        )

    assert len(queue) == 0
    async with tenant_transaction(engine, TENANT_ID) as conn:
        assert (await conn.execute(text("select count(*) from processed_event"))).scalar_one() == 0


async def test_refund_is_a_separate_ledger_entry(
    world: World,
) -> None:
    _, _, ledger, _ = world
    await _append_credit(ledger)

    refund = await ledger.append(
        TENANT_ID,
        LedgerEntryInput(
            entry_type=LedgerEntryType.REFUND,
            amount=Decimal("40.00"),
            currency="KZT",
        ),
    )

    entries = await ledger.entries(TENANT_ID, "KZT")
    assert len(entries) == 2
    assert entries[0].entry_type == "credit"
    assert refund.entry_type == "refund"
    assert await ledger.balance(TENANT_ID, "KZT") == Decimal("60.00")


async def test_parallel_webhooks_do_not_break_ledger(
    world: World,
) -> None:
    webhooks, queue, ledger, _ = world
    request = WebhookRequest(raw_body=b"{}", signature="valid")

    results = await asyncio.gather(
        webhooks.handle(TENANT_ID, FakeProvider(), request),
        webhooks.handle(TENANT_ID, FakeProvider(), request),
    )

    assert sorted(result.status for result in results) == ["accepted", "duplicate"]
    assert len(queue) == 1

    async def handler(tenant_id: uuid.UUID, event: WebhookEvent) -> None:
        await _append_credit(ledger)

    await webhooks.process_next(handler)
    assert await ledger.balance(TENANT_ID, "KZT") == Decimal("100.00")
