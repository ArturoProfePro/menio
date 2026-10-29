"""E-03: подпись, processed_event unique, async-очередь."""

from __future__ import annotations

import time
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
from app.payments.webhooks import (
    InMemoryWebhookQueue,
    InvalidWebhookSignature,
    WebhookService,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("ef000000-0000-4000-8000-000000000001")
ORDER_ID = uuid.UUID("ef000000-0000-4000-8000-000000000011")


class FakeProvider:
    name = "fake"

    async def create_invoice(self, request: InvoiceRequest) -> Invoice:
        raise NotImplementedError

    async def handle_webhook(self, request: WebhookRequest) -> WebhookEvent:
        if request.signature != "valid":
            raise ValueError("bad signature")
        return WebhookEvent(
            external_id="evt-1",
            order_id=ORDER_ID,
            amount=Decimal("100.00"),
            currency="KZT",
            status=PaymentStatus.PAID,
            payload_hash="a" * 64,
        )

    async def refund(self, request: RefundRequest) -> RefundResult:
        raise NotImplementedError


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from processed_event where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'webhooks', 'Webhooks')"),
            {"id": TENANT_ID},
        )


@pytest.fixture
async def world(
    engine: AsyncEngine,
) -> AsyncIterator[tuple[WebhookService, InMemoryWebhookQueue, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    queue = InMemoryWebhookQueue()
    try:
        yield WebhookService(engine, queue), queue, engine
    finally:
        await _cleanup(engine)


async def test_valid_webhook_is_fast_persisted_and_queued(
    world: tuple[WebhookService, InMemoryWebhookQueue, AsyncEngine],
) -> None:
    service, queue, engine = world
    started = time.perf_counter()

    result = await service.handle(
        TENANT_ID,
        FakeProvider(),
        WebhookRequest(raw_body=b"{}", signature="valid"),
    )
    elapsed = time.perf_counter() - started

    assert result.status == "accepted"
    assert elapsed < 0.2
    assert len(queue) == 1

    async with tenant_transaction(engine, TENANT_ID) as conn:
        count = (await conn.execute(text("select count(*) from processed_event"))).scalar_one()
    assert count == 1


async def test_duplicate_webhook_does_not_duplicate_or_enqueue_twice(
    world: tuple[WebhookService, InMemoryWebhookQueue, AsyncEngine],
) -> None:
    service, queue, _ = world
    request = WebhookRequest(raw_body=b"{}", signature="valid")

    first = await service.handle(TENANT_ID, FakeProvider(), request)
    second = await service.handle(TENANT_ID, FakeProvider(), request)

    assert first.status == "accepted"
    assert second.status == "duplicate"
    assert len(queue) == 1


async def test_bad_signature_creates_nothing(
    world: tuple[WebhookService, InMemoryWebhookQueue, AsyncEngine],
) -> None:
    service, queue, engine = world

    with pytest.raises(InvalidWebhookSignature):
        await service.handle(
            TENANT_ID,
            FakeProvider(),
            WebhookRequest(raw_body=b"{}", signature="bad"),
        )

    assert len(queue) == 0
    async with tenant_transaction(engine, TENANT_ID) as conn:
        count = (await conn.execute(text("select count(*) from processed_event"))).scalar_one()
    assert count == 0


async def test_worker_processes_queued_event(
    world: tuple[WebhookService, InMemoryWebhookQueue, AsyncEngine],
) -> None:
    service, _, _ = world
    await service.handle(
        TENANT_ID,
        FakeProvider(),
        WebhookRequest(raw_body=b"{}", signature="valid"),
    )

    seen: list[tuple[uuid.UUID, str]] = []

    async def handler(tenant_id: uuid.UUID, event: WebhookEvent) -> None:
        seen.append((tenant_id, event.external_id))

    assert await service.process_next(handler) is True
    assert seen == [(TENANT_ID, "evt-1")]
    assert await service.process_next(handler) is False
