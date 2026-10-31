"""Транзакция с контекстом тенанта.

``SET LOCAL`` (а не ``SET``) — обязательное условие: при пуле соединений
session-level настройка переживает запрос и отдаёт следующему клиенту чужие
строки. ``engine.begin()`` гарантирует, что и ``set_config``, и ``SET LOCAL ROLE``
живут ровно одну транзакцию.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

APP_ROLE = "menio_app"
TENANT_SETTING = "app.tenant_id"


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Кто и от имени какого тенанта выполняет запрос.

    ``venue_id`` и ``actor_id`` опциональны: гостевой сценарий знает точку,
    а фоновый воркер может работать только с тенантом.
    """

    tenant_id: uuid.UUID
    venue_id: uuid.UUID | None = None
    actor_id: uuid.UUID | None = None


async def set_tenant_context(conn: AsyncConnection, tenant_id: uuid.UUID) -> None:
    """Ставит роль приложения и ``app.tenant_id`` на текущую транзакцию.

    Оба параметра выставляются одним запросом: это экономит один сетевой
    roundtrip на каждую транзакцию, а их в горячем пути заказа и меню 2–3.

    Вызывать только внутри открытой транзакции (см. ``tenant_transaction``):
    вне транзакции PostgreSQL проигнорирует local-настройку.
    """

    if not isinstance(tenant_id, uuid.UUID):
        raise TypeError("tenant_id должен быть uuid.UUID")

    await conn.execute(
        text(
            """
            select set_config(:setting, :tenant_id, true),
                   set_config('role', :app_role, true)
            """
        ),
        {"setting": TENANT_SETTING, "tenant_id": str(tenant_id), "app_role": APP_ROLE},
    )


@asynccontextmanager
async def tenant_transaction(
    engine: AsyncEngine,
    tenant_id: uuid.UUID,
) -> AsyncIterator[AsyncConnection]:
    """Открывает транзакцию от имени роли приложения и контекста тенанта.

    Роль ``menio_app`` не суперпользователь и не обходит RLS, поэтому даже
    забытый ``where tenant_id = ...`` не отдаст чужие строки.
    """

    async with engine.begin() as conn:
        await set_tenant_context(conn, tenant_id)
        yield conn
