"""Версии темы: черновик → publish-снапшот → откат.

Preview-ссылка подписана HMAC и живёт 24 часа. Публикация переводит версию в
``published`` и архивирует предыдущую; откат возвращает предыдущий архив.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction

PREVIEW_TTL_SECONDS = 24 * 3600


class ThemeError(Exception):
    pass


class ThemeNotFound(ThemeError):
    pass


class PreviewError(ThemeError):
    pass


class ThemeDraft(BaseModel):
    tokens: dict[str, Any] = Field(default_factory=dict)
    blocks: dict[str, Any] = Field(default_factory=dict)


class ThemeView(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    version: int
    tokens: dict[str, Any]
    blocks: dict[str, Any]
    status: str
    created_at: datetime


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class ThemeService:
    def __init__(self, engine: AsyncEngine, secret: str) -> None:
        self._engine = engine
        self._secret = secret.encode("utf-8")

    async def save_draft(
        self,
        tenant_id: uuid.UUID,
        draft: ThemeDraft,
    ) -> ThemeView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            version = (
                await conn.execute(
                    text("select coalesce(max(version), 0) + 1 from theme where tenant_id = :t"),
                    {"t": tenant_id},
                )
            ).scalar_one()
            row = (
                (
                    await conn.execute(
                        text(
                            """
                            insert into theme (tenant_id, version, tokens, blocks, status)
                            values (:tenant_id, :version, cast(:tokens as jsonb),
                                    cast(:blocks as jsonb), 'draft')
                            returning id, tenant_id, version, tokens, blocks, status, created_at
                            """
                        ),
                        {
                            "tenant_id": tenant_id,
                            "version": version,
                            "tokens": _json(draft.tokens),
                            "blocks": _json(draft.blocks),
                        },
                    )
                )
                .mappings()
                .one()
            )
        return ThemeView(**row)

    async def publish(self, tenant_id: uuid.UUID, version: int) -> ThemeView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            await conn.execute(
                text(
                    """
                    update theme set status = 'archived'
                    where tenant_id = :tenant_id and status = 'published'
                    """
                ),
                {"tenant_id": tenant_id},
            )
            row = (
                (
                    await conn.execute(
                        text(
                            """
                            update theme set status = 'published'
                            where tenant_id = :tenant_id and version = :version
                            returning id, tenant_id, version, tokens, blocks, status, created_at
                            """
                        ),
                        {"tenant_id": tenant_id, "version": version},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            raise ThemeNotFound(str(version))
        return ThemeView(**row)

    async def rollback(self, tenant_id: uuid.UUID) -> ThemeView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            current = (
                await conn.execute(
                    text(
                        """
                        select version from theme
                        where tenant_id = :tenant_id and status = 'published'
                        order by version desc limit 1
                        """
                    ),
                    {"tenant_id": tenant_id},
                )
            ).scalar_one_or_none()
            previous = (
                await conn.execute(
                    text(
                        """
                        select version from theme
                        where tenant_id = :tenant_id and status = 'archived'
                        order by version desc limit 1
                        """
                    ),
                    {"tenant_id": tenant_id},
                )
            ).scalar_one_or_none()
            if previous is None:
                raise ThemeNotFound("нет предыдущего снапшота")

            if current is not None:
                await conn.execute(
                    text(
                        """
                        update theme set status = 'archived'
                        where tenant_id = :tenant_id and version = :version
                        """
                    ),
                    {"tenant_id": tenant_id, "version": current},
                )
            row = (
                (
                    await conn.execute(
                        text(
                            """
                            update theme set status = 'published'
                            where tenant_id = :tenant_id and version = :version
                            returning id, tenant_id, version, tokens, blocks, status, created_at
                            """
                        ),
                        {"tenant_id": tenant_id, "version": previous},
                    )
                )
                .mappings()
                .one()
            )
        return ThemeView(**row)

    async def get_published(self, tenant_id: uuid.UUID) -> ThemeView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """
                            select id, tenant_id, version, tokens, blocks, status, created_at
                            from theme
                            where tenant_id = :tenant_id and status = 'published'
                            order by version desc limit 1
                            """
                        ),
                        {"tenant_id": tenant_id},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            raise ThemeNotFound("нет опубликованной темы")
        return ThemeView(**row)

    def preview_token(
        self,
        tenant_id: uuid.UUID,
        version: int,
        *,
        now: int | None = None,
    ) -> str:
        expires = int(time.time() if now is None else now) + PREVIEW_TTL_SECONDS
        payload = f"{tenant_id}:{version}:{expires}"
        signature = hmac.new(self._secret, payload.encode("utf-8"), hashlib.sha256).digest()
        return f"{_b64encode(payload.encode('utf-8'))}.{_b64encode(signature)}"

    def verify_preview_token(self, token: str, *, now: int | None = None) -> tuple[uuid.UUID, int]:
        try:
            body, signature = token.split(".", 1)
            payload = _b64decode(body).decode("utf-8")
            tenant_raw, version_raw, expires_raw = payload.rsplit(":", 2)
        except (ValueError, UnicodeDecodeError) as exc:
            raise PreviewError("неверный preview-токен") from exc

        expected = hmac.new(self._secret, payload.encode("utf-8"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64decode(signature)):
            raise PreviewError("неверная подпись preview")

        if int(expires_raw) < int(time.time() if now is None else now):
            raise PreviewError("preview истёк")

        return uuid.UUID(tenant_raw), int(version_raw)


def build_preview_link(base_url: str, token: str) -> str:
    return f"{base_url.rstrip('/')}/preview/theme?token={token}"


def _json(value: dict[str, Any]) -> str:
    import json

    return json.dumps(value, ensure_ascii=False)
