"""Чтение тенанта, точки и опубликованной темы.

Доменные запросы идут через соединение с `app.tenant_id`. Единственное
исключение — `find_id_by_slug`: на входе ещё нет тенанта (control-plane),
поэтому запрос идёт без RLS-контекста, как и раньше в `directory.py`.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine


async def find_tenant_id_by_slug(engine: AsyncEngine, slug: str) -> uuid.UUID | None:
    """Control-plane: поиск тенанта до установки RLS-контекста."""

    async with engine.connect() as conn:
        result = await conn.execute(
            text("select id from tenant where slug = :slug and status = 'active'"),
            {"slug": slug},
        )
        tenant_id: uuid.UUID | None = result.scalar_one_or_none()
    return tenant_id


class TenantRepository:
    async def find_id_by_slug(self, engine: AsyncEngine, slug: str) -> uuid.UUID | None:
        return await find_tenant_id_by_slug(engine, slug)

    async def get(self, conn: AsyncConnection, tenant_id: uuid.UUID) -> Any | None:
        return (
            (
                await conn.execute(
                    text("select id, slug, name from tenant where id = :id"),
                    {"id": tenant_id},
                )
            )
            .mappings()
            .first()
        )

    async def first_venue(self, conn: AsyncConnection) -> Any | None:
        """Точка по умолчанию для гостевого приложения (пока одна на тенанта)."""

        return (
            (
                await conn.execute(
                    text(
                        """
                        select id, name, address, currency
                        from venue order by created_at limit 1
                        """
                    )
                )
            )
            .mappings()
            .first()
        )

    async def published_theme(self, conn: AsyncConnection) -> Any | None:
        return (
            (
                await conn.execute(
                    text(
                        """
                        select tokens, blocks from theme
                        where status = 'published'
                        order by version desc limit 1
                        """
                    )
                )
            )
            .mappings()
            .first()
        )
