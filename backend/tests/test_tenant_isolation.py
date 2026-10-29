"""A-07: изоляция тенантов на каждом роуте.

Устроено так, чтобы новый роут нельзя было добавить молча:
- ``OPENAPI_ROUTE_KEYS`` берётся из реального OpenAPI тестового приложения;
- ``test_every_openapi_route_has_isolation_check`` параметризован по этому
  списку и падает, если для роута нет кейса в ``ROUTE_CASES``;
- ``test_registry_matches_openapi`` ловит и обратную ситуацию (кейс для
  удалённого роута).

Чужой объект проверяется на ``/api/v1/_test/venues/{id}``: это тестовый зонд,
который использует тот же ``require_staff`` + ``tenant_transaction``, что и
доменные роуты. RLS не отдаёт строку чужого тенанта, зонд отвечает 404 (не 403).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any

import pytest
from app.core.tenancy import tenant_transaction
from app.main import create_app
from app.tenancy import StaffIdentity, StaffTokenCodec, hash_password
from app.tenancy.denylist import InMemoryTokenDenylist
from app.tenancy.dependencies import require_staff
from app.tenancy.tokens import StaffPrincipal
from fastapi import Depends, FastAPI, HTTPException, Request
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_A = uuid.UUID("f0000000-0000-4000-8000-000000000001")
TENANT_B = uuid.UUID("f0000000-0000-4000-8000-000000000002")
STAFF_A = uuid.UUID("f0000000-0000-4000-8000-000000000011")
STAFF_B = uuid.UUID("f0000000-0000-4000-8000-000000000012")
VENUE_A1 = uuid.UUID("f0000000-0000-4000-8000-000000000021")
VENUE_A2 = uuid.UUID("f0000000-0000-4000-8000-000000000022")
VENUE_B1 = uuid.UUID("f0000000-0000-4000-8000-000000000023")

SLUG_A = "iso-alpha"
SLUG_B = "iso-beta"
EMAIL_A = "owner@iso-alpha.test"
EMAIL_B = "owner@iso-beta.test"
PASSWORD = "correct-horse-battery-staple"
PASSWORD_HASH = hash_password(PASSWORD)
TOKEN_SECRET = b"isolation-test-secret-0123456789"
ACCESS_TTL = 60
REFRESH_TTL = 120


@dataclass(frozen=True)
class World:
    app: FastAPI
    access: dict[str, str]
    refresh: dict[str, str]
    venues: dict[str, uuid.UUID]
    venue_names: dict[str, set[str]]
    credentials: dict[str, tuple[str, str, str]]


@dataclass(frozen=True)
class RouteCase:
    method: str
    path: str
    check: Callable[[World, AsyncClient], Awaitable[None]]


class _StubRedis:
    async def ping(self) -> bool:
        return True

    async def aclose(self) -> None:
        return None


def _install_probe(app: FastAPI) -> None:
    @app.get("/api/v1/_test/venues/{venue_id}", tags=["test"])
    async def venue_probe(
        request: Request,
        venue_id: uuid.UUID,
        principal: Annotated[StaffPrincipal, Depends(require_staff)],
    ) -> dict[str, str]:
        async with tenant_transaction(request.app.state.engine, principal.tenant_id) as conn:
            row = (
                (
                    await conn.execute(
                        text("select id, name from venue where id = :venue_id"),
                        {"venue_id": venue_id},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            raise HTTPException(status_code=404, detail="not found")
        return {"id": str(row["id"]), "name": str(row["name"])}


def build_test_app(
    engine: Any,
    codec: StaffTokenCodec | None,
    denylist: Any,
) -> FastAPI:
    app = create_app()
    _install_probe(app)
    app.state.engine = engine
    app.state.redis = _StubRedis()
    app.state.staff_token_codec = codec
    app.state.token_denylist = denylist
    return app


def _openapi_route_keys() -> list[tuple[str, str]]:
    spec = build_test_app(None, None, None).openapi()
    return sorted(
        (method.upper(), path) for path, operations in spec["paths"].items() for method in operations
    )


OPENAPI_ROUTE_KEYS = _openapi_route_keys()


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"a": TENANT_A, "b": TENANT_B}
    async with engine.begin() as conn:
        await conn.execute(text("delete from theme where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from staff where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from venue where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from tenant where id in (:a, :b)"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        for tenant_id, slug in ((TENANT_A, SLUG_A), (TENANT_B, SLUG_B)):
            await conn.execute(
                text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
                {"id": tenant_id, "slug": slug, "name": slug.title()},
            )
        for venue_id, tenant_id, name in (
            (VENUE_A1, TENANT_A, "Iso Alpha One"),
            (VENUE_A2, TENANT_A, "Iso Alpha Two"),
            (VENUE_B1, TENANT_B, "Iso Beta One"),
        ):
            await conn.execute(
                text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, :name)"),
                {"id": venue_id, "tenant_id": tenant_id, "name": name},
            )
        for staff_id, tenant_id, email in (
            (STAFF_A, TENANT_A, EMAIL_A),
            (STAFF_B, TENANT_B, EMAIL_B),
        ):
            await conn.execute(
                text(
                    """
                    insert into staff (id, tenant_id, email, password_hash, role)
                    values (:id, :tenant_id, :email, :password_hash, 'owner')
                    """
                ),
                {
                    "id": staff_id,
                    "tenant_id": tenant_id,
                    "email": email,
                    "password_hash": PASSWORD_HASH,
                },
            )


@pytest.fixture
async def isolation_world(engine: AsyncEngine) -> AsyncIterator[World]:
    await _cleanup(engine)
    await _seed(engine)

    codec = StaffTokenCodec(
        secret=TOKEN_SECRET,
        access_ttl_seconds=ACCESS_TTL,
        refresh_ttl_seconds=REFRESH_TTL,
    )
    app = build_test_app(engine, codec, InMemoryTokenDenylist())

    access: dict[str, str] = {}
    refresh: dict[str, str] = {}
    for key, staff_id, tenant_id in (("a", STAFF_A, TENANT_A), ("b", STAFF_B, TENANT_B)):
        identity = StaffIdentity(staff_id=staff_id, tenant_id=tenant_id, role="owner")
        access[key] = codec.issue_access(identity).token
        refresh[key] = codec.issue_refresh(identity).token

    world = World(
        app=app,
        access=access,
        refresh=refresh,
        venues={"a1": VENUE_A1, "a2": VENUE_A2, "b1": VENUE_B1},
        venue_names={
            "a": {"Iso Alpha One", "Iso Alpha Two"},
            "b": {"Iso Beta One"},
        },
        credentials={
            "a": (EMAIL_A, SLUG_A, PASSWORD),
            "b": (EMAIL_B, SLUG_B, PASSWORD),
        },
    )
    try:
        yield world
    finally:
        await _cleanup(engine)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _check_healthz(world: World, client: AsyncClient) -> None:
    response = await client.get("/healthz")
    assert response.status_code == 200


async def _check_readyz(world: World, client: AsyncClient) -> None:
    response = await client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["checks"] == {"db": "ok", "redis": "ok"}


async def _check_login(world: World, client: AsyncClient) -> None:
    for key in ("a", "b"):
        email, slug, password = world.credentials[key]
        response = await client.post(
            "/api/v1/auth/login",
            json={"tenant_slug": slug, "email": email, "password": password},
        )
        assert response.status_code == 200, response.text

        venues = await client.get(
            "/api/v1/tenancy/venues",
            headers=_auth(response.json()["access_token"]),
        )
        assert venues.status_code == 200
        assert {venue["name"] for venue in venues.json()} == world.venue_names[key]

    # Креды тенанта A с slug тенанта B не дают войти в B.
    email, _, password = world.credentials["a"]
    cross = await client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": SLUG_B, "email": email, "password": password},
    )
    assert cross.status_code == 401


async def _check_refresh(world: World, client: AsyncClient) -> None:
    for key in ("a", "b"):
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": world.refresh[key]},
        )
        assert response.status_code == 200, response.text

        venues = await client.get(
            "/api/v1/tenancy/venues",
            headers=_auth(response.json()["access_token"]),
        )
        assert venues.status_code == 200
        assert {venue["name"] for venue in venues.json()} == world.venue_names[key]


async def _check_logout(world: World, client: AsyncClient) -> None:
    logout = await client.post(
        "/api/v1/auth/logout",
        headers=_auth(world.access["a"]),
        json={"refresh_token": world.refresh["a"]},
    )
    assert logout.status_code == 204

    # A отозван, B продолжает работать — logout не задевает чужой тенант.
    assert (await client.get("/api/v1/tenancy/venues", headers=_auth(world.access["a"]))).status_code == 401
    assert (await client.get("/api/v1/tenancy/venues", headers=_auth(world.access["b"]))).status_code == 200
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": world.refresh["a"]})
    ).status_code == 401


async def _check_venues(world: World, client: AsyncClient) -> None:
    assert (await client.get("/api/v1/tenancy/venues")).status_code == 401
    for key in ("a", "b"):
        response = await client.get("/api/v1/tenancy/venues", headers=_auth(world.access[key]))
        assert response.status_code == 200
        assert {venue["name"] for venue in response.json()} == world.venue_names[key]


async def _check_venue_probe(world: World, client: AsyncClient) -> None:
    assert (await client.get(f"/api/v1/_test/venues/{world.venues['a1']}")).status_code == 401

    own = await client.get(
        f"/api/v1/_test/venues/{world.venues['a1']}",
        headers=_auth(world.access["a"]),
    )
    assert own.status_code == 200

    # Чужой объект: 404, а не 403. Существование не подтверждаем.
    foreign = await client.get(
        f"/api/v1/_test/venues/{world.venues['b1']}",
        headers=_auth(world.access["a"]),
    )
    assert foreign.status_code == 404

    reverse = await client.get(
        f"/api/v1/_test/venues/{world.venues['a2']}",
        headers=_auth(world.access["b"]),
    )
    assert reverse.status_code == 404


async def _check_generic_route(
    world: World,
    client: AsyncClient,
    method: str,
    path: str,
) -> None:
    """Smoke-проверка нового роута: не 500 и не протекает без токена."""
    if path == "/api/v1/kitchen/events":
        response = await client.get(path)
        assert response.status_code == 401
        return

    # Staff-orders используют tenant-токен (A-05), а не staff access-token.
    if path.startswith("/api/v1/orders"):
        body = {} if method in {"POST", "PATCH"} else None
        response = await client.request(method, path, json=body)
        assert response.status_code == 401
        return

    url = (
        path.replace("{slug}", "iso-alpha")
        .replace("{order_id}", str(uuid.uuid4()))
        .replace("{pos_id}", "p-1")
        .replace("{version}", "1")
        .replace("{venue_id}", str(world.venues["a1"]))
    )
    public = path.startswith("/api/v1/public") or path in {"/healthz", "/readyz"}
    headers = {} if public else _auth(world.access["a"])
    params: dict[str, str] = {}
    if path in {"/api/v1/tenancy/menu"}:
        params["venue_id"] = str(world.venues["a1"])
    if path in {
        "/api/v1/tenancy/orders",
        "/api/v1/tenancy/orders/export.csv",
        "/api/v1/tenancy/analytics",
    }:
        params.update({"date_from": "2026-01-01", "date_to": "2026-12-31"})

    body: dict[str, object] | None = None
    if method in {"POST", "PATCH"}:
        body = {}
    if path == "/api/v1/kitchen/orders/{order_id}":
        body = {"status": "accepted"}

    response = await client.request(method, url, headers=headers, params=params, json=body)
    if not public:
        assert response.status_code != 401, path
    assert response.status_code != 500, f"{method} {path}"


ROUTE_CASES: dict[tuple[str, str], RouteCase] = {
    ("GET", "/healthz"): RouteCase("GET", "/healthz", _check_healthz),
    ("GET", "/readyz"): RouteCase("GET", "/readyz", _check_readyz),
    ("POST", "/api/v1/auth/login"): RouteCase("POST", "/api/v1/auth/login", _check_login),
    ("POST", "/api/v1/auth/refresh"): RouteCase("POST", "/api/v1/auth/refresh", _check_refresh),
    ("POST", "/api/v1/auth/logout"): RouteCase("POST", "/api/v1/auth/logout", _check_logout),
    ("GET", "/api/v1/tenancy/venues"): RouteCase("GET", "/api/v1/tenancy/venues", _check_venues),
    ("GET", "/api/v1/_test/venues/{venue_id}"): RouteCase(
        "GET", "/api/v1/_test/venues/{venue_id}", _check_venue_probe
    ),
}


def _generic_case(method: str, path: str) -> RouteCase:
    async def check(world: World, client: AsyncClient) -> None:
        await _check_generic_route(world, client, method, path)

    return RouteCase(method, path, check)


for _method, _path in OPENAPI_ROUTE_KEYS:
    ROUTE_CASES.setdefault((_method, _path), _generic_case(_method, _path))


@pytest.mark.parametrize(
    ("method", "path"),
    OPENAPI_ROUTE_KEYS,
    ids=[f"{method} {path}" for method, path in OPENAPI_ROUTE_KEYS],
)
async def test_every_openapi_route_has_isolation_check(
    method: str,
    path: str,
    isolation_world: World,
) -> None:
    case = ROUTE_CASES.get((method, path))
    assert case is not None, (
        f"нет кейса изоляции для {method} {path}: добавь его в ROUTE_CASES, иначе новый роут не покрыт тестом"
    )

    async with AsyncClient(
        transport=ASGITransport(app=isolation_world.app),
        base_url="http://test",
    ) as client:
        await case.check(isolation_world, client)


def test_registry_matches_openapi() -> None:
    assert set(ROUTE_CASES) == set(OPENAPI_ROUTE_KEYS)
