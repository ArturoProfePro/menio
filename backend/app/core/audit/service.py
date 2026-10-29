"""Запись в audit_log в той же транзакции, что и изменение домена."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

ENTITY_MENU = "menu_item"
ENTITY_ORDER = "orders"
ENTITY_THEME = "theme"


@dataclass(frozen=True, slots=True)
class AuditEvent:
    tenant_id: uuid.UUID
    action: str
    entity: str
    entity_id: str | None = None
    actor_id: uuid.UUID | None = None
    payload: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.action:
            raise ValueError("action не может быть пустым")
        if not self.entity:
            raise ValueError("entity не может быть пустым")


async def record(conn: AsyncConnection, event: AuditEvent) -> None:
    """Вставляет одно событие аудита.

    tenant_id обязан совпадать с ``app.tenant_id`` — иначе RLS отклонит вставку.
    payload не должен содержать секретов, телефонов и содержимого чеков.
    """

    await conn.execute(
        text(
            """
            insert into audit_log
              (tenant_id, actor_id, action, entity, entity_id, payload)
            values
              (:tenant_id, :actor_id, :action, :entity, :entity_id,
               cast(:payload as jsonb))
            """
        ),
        {
            "tenant_id": event.tenant_id,
            "actor_id": event.actor_id,
            "action": event.action,
            "entity": event.entity,
            "entity_id": event.entity_id,
            "payload": json.dumps(dict(event.payload), ensure_ascii=False),
        },
    )


@asynccontextmanager
async def audited_change(conn: AsyncConnection, event: AuditEvent) -> AsyncIterator[None]:
    """Оборачивает изменение: запись появляется только после успешного блока."""

    yield
    await record(conn, event)
