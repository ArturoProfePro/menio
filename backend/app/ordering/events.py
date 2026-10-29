"""Шина событий заказа и SSE для кухни.

В одном процессе достаточно asyncio-очередей. Для нескольких API-процессов
нужен Redis pub/sub — это отдельная инфраструктурная задача. Буфер на тенанта
позволяет восстановить пропущенные события по Last-Event-ID после разрыва SSE.
"""

from __future__ import annotations

import asyncio
import uuid
from collections import deque
from collections.abc import AsyncGenerator
from typing import Any

from pydantic import BaseModel, Field


class OrderEvent(BaseModel):
    seq: int
    type: str
    tenant_id: uuid.UUID
    order_id: uuid.UUID
    status: str
    payload: dict[str, Any] = Field(default_factory=dict)


class OrderEventBus:
    def __init__(self, buffer_size: int = 100) -> None:
        self._buffer_size = buffer_size
        self._buffers: dict[uuid.UUID, deque[OrderEvent]] = {}
        self._subscribers: dict[uuid.UUID, set[asyncio.Queue[OrderEvent]]] = {}
        self._seq: dict[uuid.UUID, int] = {}
        self._lock = asyncio.Lock()

    async def publish(
        self,
        tenant_id: uuid.UUID,
        event_type: str,
        order_id: uuid.UUID,
        status: str,
        payload: dict[str, Any] | None = None,
    ) -> OrderEvent:
        async with self._lock:
            seq = self._seq.get(tenant_id, 0) + 1
            self._seq[tenant_id] = seq
            event = OrderEvent(
                seq=seq,
                type=event_type,
                tenant_id=tenant_id,
                order_id=order_id,
                status=status,
                payload=payload or {},
            )
            self._buffers.setdefault(tenant_id, deque(maxlen=self._buffer_size)).append(event)
            for queue in self._subscribers.get(tenant_id, set()):
                queue.put_nowait(event)
        return event

    async def subscribe(
        self,
        tenant_id: uuid.UUID,
        last_event_id: int = 0,
    ) -> AsyncGenerator[OrderEvent, None]:
        queue: asyncio.Queue[OrderEvent] = asyncio.Queue()
        async with self._lock:
            self._subscribers.setdefault(tenant_id, set()).add(queue)
            backlog = [event for event in self._buffers.get(tenant_id, ()) if event.seq > last_event_id]

        try:
            for event in backlog:
                yield event
            while True:
                yield await queue.get()
        finally:
            async with self._lock:
                self._subscribers.get(tenant_id, set()).discard(queue)
