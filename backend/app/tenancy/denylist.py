"""Отзыв токенов (logout).

Access-токен короткий, refresh — длинный. При logout отзываем оба по ``jti``.
В проде — Redis (переживает рестарт API), в тестах — in-memory.
"""

from __future__ import annotations

import time
from typing import Protocol

from redis.asyncio import Redis

KEY_PREFIX = "menio:token:revoked:"


class TokenDenylist(Protocol):
    async def revoke(self, jti: str, ttl_seconds: int) -> None: ...

    async def is_revoked(self, jti: str) -> bool: ...


class InMemoryTokenDenylist:
    """Для тестов и локального однопроцессного запуска."""

    def __init__(self) -> None:
        self._until: dict[str, int] = {}

    async def revoke(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        self._until[jti] = int(time.time()) + ttl_seconds

    async def is_revoked(self, jti: str) -> bool:
        expires_at = self._until.get(jti)
        if expires_at is None:
            return False
        if expires_at <= int(time.time()):
            self._until.pop(jti, None)
            return False
        return True


class RedisTokenDenylist:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def revoke(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        await self._redis.set(f"{KEY_PREFIX}{jti}", "1", ex=ttl_seconds)

    async def is_revoked(self, jti: str) -> bool:
        return bool(await self._redis.exists(f"{KEY_PREFIX}{jti}"))
