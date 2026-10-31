"""Кэш публичного меню.

Меню читается на каждый показ, но меняется раз в несколько минут. Держим
готовый ответ в Redis коротким TTL и сбрасываем его при синке из POS.

Кэш не является источником правды: при недоступном Redis или битом значении
просто идём в БД. Гость никогда не должен увидеть ошибку из-за кэша.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from redis.asyncio import Redis

log = logging.getLogger("menio.menu.cache")

TTL_SECONDS = 15
SLUG_TTL_SECONDS = 60
KEY = "menio:menu:{tenant_id}"
SLUG_KEY = "menio:slug:{slug}"


class MenuCache:
    def __init__(self, redis: Redis | None, ttl: int = TTL_SECONDS) -> None:
        self._redis = redis
        self._ttl = ttl

    async def get(self, tenant_id: uuid.UUID) -> dict[str, Any] | None:
        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(KEY.format(tenant_id=tenant_id))
        except Exception as exc:
            log.warning("menu cache get failed", extra={"error": type(exc).__name__})
            return None
        if not raw:
            return None
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            return None
        return data if isinstance(data, dict) else None

    async def set(self, tenant_id: uuid.UUID, payload: dict[str, Any]) -> None:
        if self._redis is None:
            return
        try:
            await self._redis.set(
                KEY.format(tenant_id=tenant_id),
                json.dumps(payload, ensure_ascii=False),
                ex=self._ttl,
            )
        except Exception as exc:
            log.warning("menu cache set failed", extra={"error": type(exc).__name__})

    async def get_tenant_id(self, slug: str) -> uuid.UUID | None:
        """Резолв slug в tenant_id без запроса в БД (TTL 60 с)."""

        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(SLUG_KEY.format(slug=slug))
        except Exception as exc:
            log.warning("slug cache get failed", extra={"error": type(exc).__name__})
            return None
        if not raw:
            return None
        try:
            return uuid.UUID(str(raw))
        except (ValueError, TypeError):
            return None

    async def set_tenant_id(self, slug: str, tenant_id: uuid.UUID) -> None:
        if self._redis is None:
            return
        try:
            await self._redis.set(
                SLUG_KEY.format(slug=slug), str(tenant_id), ex=SLUG_TTL_SECONDS
            )
        except Exception as exc:
            log.warning("slug cache set failed", extra={"error": type(exc).__name__})

    async def invalidate(self, tenant_id: uuid.UUID) -> None:
        if self._redis is None:
            return
        try:
            await self._redis.delete(KEY.format(tenant_id=tenant_id))
        except Exception as exc:
            log.warning("menu cache invalidate failed", extra={"error": type(exc).__name__})
