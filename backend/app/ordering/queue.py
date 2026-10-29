"""Очередь повторной отправки заказов в POS.

Заказ сохраняется в БД до вызова POS. Если POS недоступен, id заказа кладётся
в очередь. В проде — Redis-список, в тестах — in-memory реализация.
"""

from __future__ import annotations

import json
import uuid
from typing import Protocol

from redis.asyncio import Redis

REDIS_KEY = "menio:pos:retry"


class PosRetryQueue(Protocol):
    async def enqueue(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> None: ...

    async def pop(self) -> tuple[uuid.UUID, uuid.UUID] | None: ...


class InMemoryPosRetryQueue:
    def __init__(self) -> None:
        self._items: list[tuple[uuid.UUID, uuid.UUID]] = []

    async def enqueue(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> None:
        self._items.append((tenant_id, order_id))

    async def pop(self) -> tuple[uuid.UUID, uuid.UUID] | None:
        return self._items.pop(0) if self._items else None

    def __len__(self) -> int:
        return len(self._items)


class RedisPosRetryQueue:
    def __init__(self, redis: Redis, key: str = REDIS_KEY) -> None:
        self._redis = redis
        self._key = key

    async def enqueue(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> None:
        payload = json.dumps({"tenant_id": str(tenant_id), "order_id": str(order_id)})
        await self._redis.rpush(self._key, payload)

    async def pop(self) -> tuple[uuid.UUID, uuid.UUID] | None:
        raw = await self._redis.lpop(self._key)
        if not isinstance(raw, (bytes, str)):
            return None
        try:
            payload = json.loads(raw)
            return uuid.UUID(payload["tenant_id"]), uuid.UUID(payload["order_id"])
        except (ValueError, KeyError, TypeError):
            # Битое сообщение не должно останавливать очередь.
            return None
