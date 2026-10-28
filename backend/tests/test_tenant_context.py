"""A-05: контекст тенанта на транзакцию.

Проверяем три обещания задачи:
1. ``set_config`` вызывается с ``is_local => true``;
2. два последовательных запроса разных тенантов в одном пуле не протекают;
3. без токена эндпоинт отдаёт 401 до первого SQL.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any

import pytest
from app.core.config import get_settings
from app.core.tenancy import (
    InvalidTenantToken,
    TenantContext,
    TenantTokenCodec,
    get_tenant_connection,
    tenant_transaction,
)
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

TENANT_A = uuid.UUID("aaaaaaaa-0000-4000-8000-000000000001")
TENANT_B = uuid.UUID("bbbbbbbb-0000-4000-8000-000000000002")
TOKEN_SECRET = "test-tenant-token-secret-0123456789"
TOKEN_TTL = 300


def _codec() -> TenantTokenCodec:
    return TenantTokenCodec(secret=TOKEN_SECRET.encode("utf-8"), ttl_seconds=TOKEN_TTL)


async def _cleanup(conn: AsyncConnection) -> None:
    params = {"a": TENANT_A, "b": TENANT_B}
    await conn.execute(text("delete from menu_item where tenant_id in (:a, :b)"), params)
    await conn.execute(text("delete from venue where tenant_id in (:a, :b)"), params)
    await conn.execute(text("delete from tenant where id in (:a, :b)"), params)


@pytest.fixture
async def seeded(engine: AsyncEngine) -> AsyncIterator[None]:
    """Коммитит два тенанта: контекстная транзакция идёт отдельным соединением."""

    async with engine.begin() as conn:
        await _cleanup(conn)
        for tenant_id, slug in ((TENANT_A, "ctx-alpha"), (TENANT_B, "ctx-beta")):
            await conn.execute(
                text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
                {"id": tenant_id, "slug": slug, "name": slug.title()},
            )
            await conn.execute(
                text("insert into venue (tenant_id, name) values (:tenant_id, :name)"),
                {"tenant_id": tenant_id, "name": f"{slug}-venue"},
            )
            await conn.execute(
                text(
                    """
                    insert into menu_item (tenant_id, venue_id, pos_id, name, price)
                    select :tenant_id, v.id, 'ctx-1', :name, 1000.00
                    from venue v where v.tenant_id = :tenant_id
                    """
                ),
                {"tenant_id": tenant_id, "name": f"{slug}-dish"},
            )
    try:
        yield
    finally:
        async with engine.begin() as conn:
            await _cleanup(conn)


def _pooled_engine() -> AsyncEngine:
    # pool_size=1 — ровно один физический коннект, чтобы утечка контекста была видна.
    return create_async_engine(get_settings().database_url, pool_size=1, max_overflow=0)


async def _tenant_ids(conn: AsyncConnection, table: str = "menu_item") -> list[uuid.UUID]:
    result = await conn.execute(text(f"select tenant_id from {table}"))
    return list(result.scalars().all())


async def _current_setting(conn: AsyncConnection) -> str | None:
    result = await conn.execute(text("select current_setting('app.tenant_id', true)"))
    return result.scalar_one()


async def test_set_config_is_local(seeded: None) -> None:
    engine = _pooled_engine()
    statements: list[str] = []

    def capture(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        async with tenant_transaction(engine, TENANT_A) as conn:
            assert await _current_setting(conn) == str(TENANT_A)

        assert any("set_config" in s and ", true)" in s for s in statements), statements

        # Тот же коннект после коммита: local-настройка сброшена, RLS не видит ничего.
        async with engine.begin() as conn:
            await conn.execute(text("set local role menio_app"))
            assert await _current_setting(conn) in (None, "")
            assert await _tenant_ids(conn) == []
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)
        await engine.dispose()


async def test_two_tenants_in_one_pool_do_not_leak(seeded: None) -> None:
    engine = _pooled_engine()
    try:
        async with tenant_transaction(engine, TENANT_A) as conn:
            assert await _tenant_ids(conn) == [TENANT_A]

        # Между запросами контекста нет: соединение из пула не помнит TENANT_A.
        async with engine.begin() as conn:
            await conn.execute(text("set local role menio_app"))
            assert await _tenant_ids(conn) == []

        async with tenant_transaction(engine, TENANT_B) as conn:
            assert await _tenant_ids(conn) == [TENANT_B]
    finally:
        await engine.dispose()


def test_token_roundtrip_rejects_tampering_and_expiry() -> None:
    codec = _codec()
    token = codec.issue(TenantContext(TENANT_A, venue_id=uuid.uuid4()), now=1_000)

    context = codec.verify(token, now=1_001)
    assert context.tenant_id == TENANT_A
    assert context.venue_id is not None

    with pytest.raises(InvalidTenantToken):
        codec.verify(f"{token}x", now=1_001)

    expired = codec.issue(TenantContext(TENANT_A), now=0)
    with pytest.raises(InvalidTenantToken):
        codec.verify(expired, now=TOKEN_TTL + 1)


class _SqlBombEngine:
    """Падает, если до проверки токена кто-то попытался открыть SQL-транзакцию."""

    def __init__(self) -> None:
        self.begin_calls = 0

    def begin(self) -> Any:
        self.begin_calls += 1
        raise AssertionError("SQL выполнен до проверки токена")


def _make_app(engine: Any, codec: TenantTokenCodec | None = None) -> FastAPI:
    app = FastAPI()
    app.state.engine = engine
    if codec is not None:
        app.state.tenant_token_codec = codec

    @app.get("/protected")
    async def protected(
        conn: Annotated[AsyncConnection, Depends(get_tenant_connection)],
    ) -> dict[str, list[str]]:
        rows = await _tenant_ids(conn)
        return {"tenant_ids": [str(row) for row in rows]}

    return app


async def _request(app: FastAPI, *, authorization: str | None = None) -> Any:
    headers = {"Authorization": authorization} if authorization else {}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get("/protected", headers=headers)


async def test_endpoint_without_or_with_bad_token_returns_401_before_sql(seeded: None) -> None:
    codec = _codec()
    bomb = _SqlBombEngine()
    app = _make_app(bomb, codec)

    for authorization in (
        None,
        "Bearer not-a-token",
        f"Bearer {codec.issue(TenantContext(TENANT_A), now=0)}",  # истёк
        "Basic dXNlcjpwYXNz",
    ):
        response = await _request(app, authorization=authorization)
        assert response.status_code == 401, authorization
        assert response.headers["www-authenticate"] == "Bearer"

    assert bomb.begin_calls == 0


async def test_endpoint_with_token_sees_only_own_tenant(seeded: None) -> None:
    engine = _pooled_engine()
    codec = _codec()
    app = _make_app(engine, codec)
    try:
        for tenant_id in (TENANT_A, TENANT_B):
            token = codec.issue(TenantContext(tenant_id))
            response = await _request(app, authorization=f"Bearer {token}")
            assert response.status_code == 200
            assert response.json() == {"tenant_ids": [str(tenant_id)]}
    finally:
        await engine.dispose()
