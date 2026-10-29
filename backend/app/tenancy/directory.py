"""Поиск тенанта по slug до установки RLS-контекста.

Это control-plane операция: на входе ещё нет ``app.tenant_id``, поэтому запрос
идёт отдельным соединением. В локальном стенде и тестах оно принадлежит
суперпользователю ``menio``. В проде для этого нужен отдельный
control-plane DSN или SECURITY DEFINER функция; доменные запросы по-прежнему
ходят только через ``tenant_transaction``.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


async def find_tenant_id_by_slug(engine: AsyncEngine, slug: str) -> uuid.UUID | None:
    async with engine.connect() as conn:
        result = await conn.execute(
            text("select id from tenant where slug = :slug and status = 'active'"),
            {"slug": slug},
        )
        tenant_id: uuid.UUID | None = result.scalar_one_or_none()
    return tenant_id
