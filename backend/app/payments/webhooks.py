"""Вебхуки: подпись → persist → быстрый ответ → async-обработка.

Ключевой инвариант: никакой бизнес-логики до проверки подписи. После проверки
событие фиксируется в ``processed_event`` (unique по external_id), а работа
уходит в очередь. Повторный вебхук не создаёт вторую запись.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from app.core.tenancy.context import tenant_transaction
from app.payments.dto import WebhookEvent, WebhookRequest
from app.payments.port import PaymentProvider
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


class InvalidWebhookSignature(Exception):
    pass


class WebhookResult:
    def __init__(self, status: str, external_id: str) -> None:
        self.status = status
        self.external_id = external_id


@dataclass(frozen=True, slots=True)
class WebhookJob:
    tenant_id: uuid.UUID
    event: WebhookEvent


class WebhookQueue(Protocol):
    async def enqueue(self, job: WebhookJob) -> None: ...

    async def pop(self) -> WebhookJob | None: ...


class InMemoryWebhookQueue:
    def __init__(self) -> None:
        self._items: list[WebhookJob] = []

    async def enqueue(self, job: WebhookJob) -> None:
        self._items.append(job)

    async def pop(self) -> WebhookJob | None:
        return self._items.pop(0) if self._items else None

    def __len__(self) -> int:
        return len(self._items)


class WebhookService:
    def __init__(self, engine: AsyncEngine, queue: WebhookQueue) -> None:
        self._engine = engine
        self._queue = queue

    async def handle(
        self,
        tenant_id: uuid.UUID,
        provider: PaymentProvider,
        request: WebhookRequest,
    ) -> WebhookResult:
        try:
            event = await provider.handle_webhook(request)
        except Exception as exc:
            raise InvalidWebhookSignature("вебхук не прошёл проверку подписи") from exc

        async with tenant_transaction(self._engine, tenant_id) as conn:
            inserted = (
                await conn.execute(
                    text(
                        """
                        insert into processed_event
                          (tenant_id, provider, external_id, payload_hash)
                        values
                          (:tenant_id, :provider, :external_id, :payload_hash)
                        on conflict (tenant_id, provider, external_id) do nothing
                        returning id
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "provider": provider.name,
                        "external_id": event.external_id,
                        "payload_hash": event.payload_hash,
                    },
                )
            ).first()

        if inserted is None:
            return WebhookResult("duplicate", event.external_id)

        await self._queue.enqueue(WebhookJob(tenant_id=tenant_id, event=event))
        return WebhookResult("accepted", event.external_id)

    async def process_next(
        self,
        handler: Callable[[uuid.UUID, WebhookEvent], Awaitable[None]],
    ) -> bool:
        job = await self._queue.pop()
        if job is None:
            return False
        await handler(job.tenant_id, job.event)
        return True
