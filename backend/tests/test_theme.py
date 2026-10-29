"""D-08: черновик, publish-снапшот, откат и preview-токен."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from app.tenancy.theme import (
    PREVIEW_TTL_SECONDS,
    PreviewError,
    ThemeDraft,
    ThemeNotFound,
    ThemeService,
    build_preview_link,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("ec000000-0000-4000-8000-000000000001")
SECRET = "theme-preview-secret"


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from theme where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'theme', 'Theme')"),
            {"id": TENANT_ID},
        )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[ThemeService, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield ThemeService(engine, SECRET), engine
    finally:
        await _cleanup(engine)


async def test_publish_creates_snapshot_and_rollback_returns_previous(
    world: tuple[ThemeService, AsyncEngine],
) -> None:
    service, engine = world

    v1 = await service.save_draft(TENANT_ID, ThemeDraft(tokens={"color.bg": "#111111"}))
    await service.publish(TENANT_ID, v1.version)

    v2 = await service.save_draft(TENANT_ID, ThemeDraft(tokens={"color.bg": "#222222"}))
    await service.publish(TENANT_ID, v2.version)

    published = await service.get_published(TENANT_ID)
    assert published.version == 2

    rolled = await service.rollback(TENANT_ID)
    assert rolled.version == 1
    assert rolled.tokens["color.bg"] == "#111111"

    async with engine.begin() as conn:
        statuses = dict(
            (await conn.execute(text("select version, status from theme order by version"))).all()
        )
    assert statuses == {1: "published", 2: "archived"}


async def test_rollback_without_snapshot_is_an_error(
    world: tuple[ThemeService, AsyncEngine],
) -> None:
    service, _ = world
    with pytest.raises(ThemeNotFound):
        await service.rollback(TENANT_ID)


def test_preview_token_lives_24h_and_detects_tampering(world: tuple[ThemeService, AsyncEngine]) -> None:
    service, _ = world
    token = service.preview_token(TENANT_ID, 1, now=1_000)

    assert service.verify_preview_token(token, now=1_000 + PREVIEW_TTL_SECONDS) == (TENANT_ID, 1)

    with pytest.raises(PreviewError):
        service.verify_preview_token(token, now=1_000 + PREVIEW_TTL_SECONDS + 1)

    with pytest.raises(PreviewError):
        service.verify_preview_token(f"{token}x")

    link = build_preview_link("https://admin.menio.kz", token)
    assert link.startswith("https://admin.menio.kz/preview/theme?token=")
