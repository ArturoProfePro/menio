"""A-06: auth стаффа и роли.

Проверяем приёмку:
- login/logout/refresh работают (с ротацией refresh и отзывом по jti);
- owner видит все точки тенанта, manager — только назначенную;
- пароли хешируются и проверяются только как Argon2id.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from app.tenancy import (
    StaffTokenCodec,
    auth_router,
    hash_password,
    venues_router,
    verify_password,
)
from app.tenancy.denylist import InMemoryTokenDenylist
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("cccccccc-0000-4000-8000-000000000003")
VENUE_ONE = uuid.UUID("dddddddd-0000-4000-8000-000000000004")
VENUE_TWO = uuid.UUID("eeeeeeee-0000-4000-8000-000000000005")
TENANT_SLUG = "auth-alpha"
OWNER_EMAIL = "owner@alpha.test"
MANAGER_EMAIL = "manager@alpha.test"
PASSWORD = "correct-horse-battery-staple"
TOKEN_SECRET = b"staff-test-secret-0123456789abcdef"
ACCESS_TTL = 60
REFRESH_TTL = 120


async def _cleanup(conn: Any) -> None:
    await conn.execute(text("delete from staff where tenant_id = :tenant_id"), {"tenant_id": TENANT_ID})
    await conn.execute(text("delete from venue where tenant_id = :tenant_id"), {"tenant_id": TENANT_ID})
    await conn.execute(text("delete from tenant where id = :tenant_id"), {"tenant_id": TENANT_ID})


@pytest.fixture
async def seeded_auth(engine: AsyncEngine) -> AsyncIterator[None]:
    password_hash = hash_password(PASSWORD)
    async with engine.begin() as conn:
        await _cleanup(conn)
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
            {"id": TENANT_ID, "slug": TENANT_SLUG, "name": "Alpha"},
        )
        for venue_id, name in ((VENUE_ONE, "Alpha One"), (VENUE_TWO, "Alpha Two")):
            await conn.execute(
                text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, :name)"),
                {"id": venue_id, "tenant_id": TENANT_ID, "name": name},
            )
        for email, role, venue_id in (
            (OWNER_EMAIL, "owner", None),
            (MANAGER_EMAIL, "manager", VENUE_ONE),
        ):
            await conn.execute(
                text(
                    """
                    insert into staff (tenant_id, venue_id, email, password_hash, role)
                    values (:tenant_id, :venue_id, :email, :password_hash, :role)
                    """
                ),
                {
                    "tenant_id": TENANT_ID,
                    "venue_id": venue_id,
                    "email": email,
                    "password_hash": password_hash,
                    "role": role,
                },
            )
    try:
        yield
    finally:
        async with engine.begin() as conn:
            await _cleanup(conn)


def _make_app(engine: Any) -> FastAPI:
    app = FastAPI()
    app.state.engine = engine
    app.state.staff_token_codec = StaffTokenCodec(
        secret=TOKEN_SECRET,
        access_ttl_seconds=ACCESS_TTL,
        refresh_ttl_seconds=REFRESH_TTL,
    )
    app.state.token_denylist = InMemoryTokenDenylist()
    app.include_router(auth_router)
    app.include_router(venues_router)
    return app


@pytest.fixture
async def auth_app(engine: AsyncEngine, seeded_auth: None) -> AsyncIterator[FastAPI]:
    yield _make_app(engine)


def _client(app: FastAPI) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _login(
    client: AsyncClient,
    *,
    email: str = OWNER_EMAIL,
    password: str = PASSWORD,
    slug: str = TENANT_SLUG,
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": slug, "email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _headers(pair: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {pair['access_token']}"}


def test_passwords_are_argon2id_only() -> None:
    encoded = hash_password(PASSWORD)

    assert encoded.startswith("$argon2id$")
    assert verify_password(PASSWORD, encoded)
    assert not verify_password("wrong-password", encoded)

    # Другие варианты Argon2 не принимаются, даже если библиотека их понимает.
    assert not verify_password(PASSWORD, "$argon2i$v=19$m=65536,t=3,p=4$c2FsdA$aGFzaA")
    assert not verify_password(PASSWORD, "$argon2d$v=19$m=65536,t=3,p=4$c2FsdA$aGFzaA")


async def test_login_refresh_logout_flow(auth_app: FastAPI) -> None:
    async with _client(auth_app) as client:
        pair = await _login(client)
        assert pair["token_type"] == "bearer"
        assert pair["expires_in"] == ACCESS_TTL

        venues = await client.get("/api/v1/tenancy/venues", headers=_headers(pair))
        assert venues.status_code == 200
        assert {venue["name"] for venue in venues.json()} == {"Alpha One", "Alpha Two"}

        refreshed = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": pair["refresh_token"]},
        )
        assert refreshed.status_code == 200, refreshed.text
        new_pair = refreshed.json()
        assert new_pair["refresh_token"] != pair["refresh_token"]

        # Ротация: старый refresh больше не работает.
        reused = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": pair["refresh_token"]},
        )
        assert reused.status_code == 401

        logout = await client.post(
            "/api/v1/auth/logout",
            headers=_headers(new_pair),
            json={"refresh_token": new_pair["refresh_token"]},
        )
        assert logout.status_code == 204

        assert (await client.get("/api/v1/tenancy/venues", headers=_headers(new_pair))).status_code == 401
        assert (
            await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": new_pair["refresh_token"]},
            )
        ).status_code == 401


async def test_owner_and_manager_see_only_allowed_venues(auth_app: FastAPI) -> None:
    async with _client(auth_app) as client:
        owner = await _login(client, email=OWNER_EMAIL)
        manager = await _login(client, email=MANAGER_EMAIL)

        owner_venues = await client.get("/api/v1/tenancy/venues", headers=_headers(owner))
        manager_venues = await client.get("/api/v1/tenancy/venues", headers=_headers(manager))

        assert owner_venues.status_code == 200
        assert manager_venues.status_code == 200
        assert {venue["name"] for venue in owner_venues.json()} == {"Alpha One", "Alpha Two"}
        assert [venue["name"] for venue in manager_venues.json()] == ["Alpha One"]


@pytest.mark.parametrize(
    ("slug", "email", "password"),
    [
        (TENANT_SLUG, OWNER_EMAIL, "wrong-password"),
        (TENANT_SLUG, "nobody@alpha.test", PASSWORD),
        ("no-such-tenant", OWNER_EMAIL, PASSWORD),
    ],
)
async def test_login_failures_do_not_reveal_reason(
    auth_app: FastAPI,
    slug: str,
    email: str,
    password: str,
) -> None:
    async with _client(auth_app) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"tenant_slug": slug, "email": email, "password": password},
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "invalid credentials"


async def test_access_and_refresh_tokens_are_not_interchangeable(auth_app: FastAPI) -> None:
    async with _client(auth_app) as client:
        pair = await _login(client)

        as_access = await client.get(
            "/api/v1/tenancy/venues",
            headers={"Authorization": f"Bearer {pair['refresh_token']}"},
        )
        as_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": pair["access_token"]},
        )

    assert as_access.status_code == 401
    assert as_refresh.status_code == 401


class _SqlBombEngine:
    def __init__(self) -> None:
        self.begin_calls = 0

    def begin(self) -> Any:
        self.begin_calls += 1
        raise AssertionError("SQL выполнен до проверки access-токена")

    def connect(self) -> Any:
        self.begin_calls += 1
        raise AssertionError("SQL выполнен до проверки access-токена")


async def test_venues_requires_token_before_sql(seeded_auth: None) -> None:
    bomb = _SqlBombEngine()
    app = _make_app(bomb)

    async with _client(app) as client:
        assert (await client.get("/api/v1/tenancy/venues")).status_code == 401
        assert (
            await client.get(
                "/api/v1/tenancy/venues",
                headers={"Authorization": "Bearer not-a-token"},
            )
        ).status_code == 401

    assert bomb.begin_calls == 0
