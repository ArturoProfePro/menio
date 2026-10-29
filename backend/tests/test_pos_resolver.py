"""ARCH-01: POS выбирается по точке, а не один на процесс.

Без этого два тенанта отправляли заказы в один POS одного клиента — самый
дорогой из возможных баг мультитенантности.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator

import pytest
from app.core.tenancy.context import tenant_transaction
from app.pos.dto import PosMenu, PosOrder, PosOrderResult, PosOrderStatus, StopListUpdate
from app.pos.iiko import IikoAdapter
from app.pos.poster import PosterAdapter
from app.pos.resolver import DbPosResolver, StaticPosResolver
from app.tenancy.onboarding import SecretBox
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_A = uuid.UUID("e5000000-0000-4000-8000-000000000001")
TENANT_B = uuid.UUID("e5000000-0000-4000-8000-000000000002")
VENUE_A = uuid.UUID("e5000000-0000-4000-8000-000000000011")
VENUE_B = uuid.UUID("e5000000-0000-4000-8000-000000000012")
CONNECTION_A = uuid.UUID("e5000000-0000-4000-8000-000000000021")
CONNECTION_B = uuid.UUID("e5000000-0000-4000-8000-000000000022")


class FakeFallback:
    capabilities = None

    async def pull_menu(self) -> PosMenu:
        raise NotImplementedError

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        raise NotImplementedError

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        raise NotImplementedError

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        raise NotImplementedError


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"a": TENANT_A, "b": TENANT_B}
    async with engine.begin() as conn:
        await conn.execute(text("delete from pos_connection where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from venue where tenant_id in (:a, :b)"), params)
        await conn.execute(text("delete from tenant where id in (:a, :b)"), params)


async def _seed(engine: AsyncEngine, secret_box: SecretBox) -> None:
    async with engine.begin() as conn:
        for tenant_id, venue_id, connection_id, slug, provider, base_url, key in (
            (TENANT_A, VENUE_A, CONNECTION_A, "pos-alpha", "poster", "http://alpha.pos", "ka"),
            (TENANT_B, VENUE_B, CONNECTION_B, "pos-beta", "iiko", "http://beta.pos", "kb"),
        ):
            await conn.execute(
                text("insert into tenant (id, slug, name) values (:id, :slug, :name)"),
                {"id": tenant_id, "slug": slug, "name": slug},
            )
            await conn.execute(
                text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
                {"id": venue_id, "tenant_id": tenant_id},
            )
            encrypted = secret_box.encrypt(json.dumps({"api_key": key, "base_url": base_url, "login": None}))
            await conn.execute(
                text(
                    """
                    insert into pos_connection
                      (id, tenant_id, venue_id, provider, status, credentials_enc)
                    values
                      (:id, :tenant_id, :venue_id, :provider, 'connected', :credentials)
                    """
                ),
                {
                    "id": connection_id,
                    "tenant_id": tenant_id,
                    "venue_id": venue_id,
                    "provider": provider,
                    "credentials": encrypted,
                },
            )


@pytest.fixture
def secret_box() -> SecretBox:
    return SecretBox(Fernet.generate_key().decode("ascii"))


@pytest.fixture
async def world(engine: AsyncEngine, secret_box: SecretBox) -> AsyncIterator[DbPosResolver]:
    await _cleanup(engine)
    await _seed(engine, secret_box)
    try:
        yield DbPosResolver(engine, secret_box)
    finally:
        await _cleanup(engine)


async def test_each_venue_gets_its_own_adapter(world: DbPosResolver) -> None:
    adapter_a = await world.for_venue(TENANT_A, VENUE_A)
    adapter_b = await world.for_venue(TENANT_B, VENUE_B)

    assert isinstance(adapter_a, PosterAdapter)
    assert isinstance(adapter_b, IikoAdapter)
    assert adapter_a._base_url == "http://alpha.pos"
    assert adapter_b._base_url == "http://beta.pos"


async def test_tenant_cannot_reach_another_tenants_connection(world: DbPosResolver) -> None:
    """RLS в резолвере: чужой tenant_id не должен находить подключение."""

    assert await world.for_venue(TENANT_A, VENUE_B) is None
    assert await world.for_venue(uuid.uuid4(), VENUE_A) is None


async def test_missing_connection_falls_back(engine: AsyncEngine, secret_box: SecretBox) -> None:
    fallback = FakeFallback()
    resolver = DbPosResolver(engine, secret_box, fallback=fallback)  # type: ignore[arg-type]

    assert await resolver.for_venue(TENANT_A, uuid.uuid4()) is fallback


async def test_reconnect_invalidates_cache(engine: AsyncEngine, secret_box: SecretBox) -> None:
    await _cleanup(engine)
    await _seed(engine, secret_box)
    resolver = DbPosResolver(engine, secret_box)

    first = await resolver.for_venue(TENANT_A, VENUE_A)
    assert first is not None

    async with tenant_transaction(engine, TENANT_A) as conn:
        await conn.execute(
            text(
                """
                update pos_connection
                set credentials_enc = :credentials, updated_at = now()
                where id = :id
                """
            ),
            {
                "id": CONNECTION_A,
                "credentials": secret_box.encrypt(
                    json.dumps({"api_key": "new", "base_url": "http://alpha-new.pos"})
                ),
            },
        )

    second = await resolver.for_venue(TENANT_A, VENUE_A)
    assert second is not None
    assert second is not first
    assert second._base_url == "http://alpha-new.pos"

    await _cleanup(engine)


async def test_static_resolver_serves_same_adapter(engine: AsyncEngine) -> None:
    adapter = PosterAdapter("http://dev.pos")
    resolver = StaticPosResolver(adapter)

    assert await resolver.for_venue(TENANT_A, VENUE_A) is adapter
    assert await resolver.for_venue(TENANT_B, VENUE_B) is adapter
