"""Резолвер POS: какой адаптер обслуживает конкретную точку.

Мультитенантность обязана доходить до интеграции: у тенанта A и тенанта B
разные ключи и разные адреса POS. Поэтому адаптер выбирается по
`pos_connection`, а не берётся один на процесс.

`StaticPosResolver` — для dev, тестов и одного пилота, когда подключение ещё
не заведено в БД.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction
from app.pos.factory import build_adapter
from app.pos.port import PosPort

log = logging.getLogger("menio.pos")


class PosResolver(Protocol):
    async def for_venue(self, tenant_id: uuid.UUID, venue_id: uuid.UUID) -> PosPort | None: ...


class StaticPosResolver:
    """Один адаптер на всё приложение."""

    def __init__(self, adapter: PosPort | None) -> None:
        self._adapter = adapter

    async def for_venue(self, tenant_id: uuid.UUID, venue_id: uuid.UUID) -> PosPort | None:
        return self._adapter

    def invalidate(self, venue_id: uuid.UUID) -> None:
        """Совместимость с интерфейсом DbPosResolver: кэша нет."""


@dataclass(slots=True)
class _CachedAdapter:
    version: Any
    adapter: PosPort


class DbPosResolver:
    """Адаптер из зашифрованной строки `pos_connection` точки.

    На каждый заказ — один индексный запрос (id, provider, status, updated_at,
    credentials_enc). Расшифровка и создание клиента кэшируются до изменения
    строки: после переподключения POS `updated_at` меняется и кэш сбрасывается.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        secret_box: Any,
        *,
        fallback: PosPort | None = None,
    ) -> None:
        self._engine = engine
        self._secret_box = secret_box
        self._fallback = fallback
        self._cache: dict[uuid.UUID, _CachedAdapter] = {}

    async def for_venue(self, tenant_id: uuid.UUID, venue_id: uuid.UUID) -> PosPort | None:
        row = await self._load(tenant_id, venue_id)
        if row is None or row["status"] != "connected" or not row["credentials_enc"]:
            return self._fallback

        cached = self._cache.get(venue_id)
        version = (row["id"], row["updated_at"])
        if cached is not None and cached.version == version:
            return cached.adapter

        try:
            payload = json.loads(self._secret_box.decrypt(row["credentials_enc"]))
            adapter = build_adapter(
                str(row["provider"]),
                base_url=str(payload["base_url"]),
                api_key=payload.get("api_key"),
                login=payload.get("login"),
            )
        except Exception as exc:  # битый ключ не должен ронять заказ
            log.warning(
                "pos connection unusable",
                extra={
                    "tenant_id": str(tenant_id),
                    "venue_id": str(venue_id),
                    "error": type(exc).__name__,
                },
            )
            self._cache.pop(venue_id, None)
            return self._fallback

        self._cache[venue_id] = _CachedAdapter(version=version, adapter=adapter)
        return adapter

    def invalidate(self, venue_id: uuid.UUID) -> None:
        self._cache.pop(venue_id, None)

    async def _load(self, tenant_id: uuid.UUID, venue_id: uuid.UUID) -> Any | None:
        try:
            async with tenant_transaction(self._engine, tenant_id) as conn:
                return (
                    (
                        await conn.execute(
                            text(
                                """
                                select id, provider, status, credentials_enc, updated_at
                                from pos_connection
                                where venue_id = :venue_id
                                order by updated_at desc
                                limit 1
                                """
                            ),
                            {"venue_id": venue_id},
                        )
                    )
                    .mappings()
                    .first()
                )
        except Exception as exc:  # БД недоступна — работаем на fallback, не теряя заказ
            log.warning(
                "pos connection lookup failed",
                extra={"tenant_id": str(tenant_id), "error": type(exc).__name__},
            )
            return None
