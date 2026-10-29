"""D-02: подключение POS, импорт меню и шифрование ключа."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator

import pytest
from app.core.tenancy.context import tenant_transaction
from app.pos.dto import (
    PosCapabilities,
    PosMenu,
    PosMenuCategory,
    PosMenuItem,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListUpdate,
)
from app.pos.poster import PosUnavailable
from app.tenancy.onboarding import (
    ConnectRequest,
    OnboardingError,
    OnboardingNotConfigured,
    OnboardingService,
    PosConnectionError,
    PosCredentials,
    SecretBox,
    get_secret_box,
)
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("b8000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("b8000000-0000-4000-8000-000000000011")
SECRET = "super-secret-pos-key"


class FakePos:
    capabilities = PosCapabilities(ordering=True, stop_list=True, modifiers=True, fiscal=False)

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    async def pull_menu(self) -> PosMenu:
        if self.fail:
            raise PosUnavailable("bad key")
        return PosMenu(
            categories=(PosMenuCategory(pos_id="cat-1", name="Салаты"),),
            items=(
                PosMenuItem(
                    pos_id="p-1",
                    category_pos_id="cat-1",
                    name="Цезарь",
                    price="2900.00",
                    currency="KZT",
                ),
            ),
        )

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        raise NotImplementedError

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        raise NotImplementedError

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        raise NotImplementedError


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from pos_connection where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from menu_item where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from menu_category where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from venue where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'onboard', 'Onboard')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )


def _request() -> ConnectRequest:
    return ConnectRequest(
        provider="poster",
        venue_id=VENUE_ID,
        credentials=PosCredentials(api_key=SECRET, base_url="https://mock.poster"),
    )


@pytest.fixture
async def world(engine: AsyncEngine) -> AsyncIterator[tuple[OnboardingService, AsyncEngine]]:
    await _cleanup(engine)
    await _seed(engine)
    service = OnboardingService(engine, SecretBox(Fernet.generate_key().decode("ascii")))
    try:
        yield service, engine
    finally:
        await _cleanup(engine)


async def test_connect_imports_menu_and_encrypts_key(world: tuple[OnboardingService, AsyncEngine]) -> None:
    service, engine = world

    result = await service.connect(TENANT_ID, _request(), FakePos())

    assert result.status == "connected"
    assert result.categories == 1
    assert result.items == 1

    async with tenant_transaction(engine, TENANT_ID) as conn:
        row = (
            (
                await conn.execute(
                    text(
                        """
                        select status, credentials_enc, capabilities
                        from pos_connection
                        where tenant_id = :tenant_id
                        """
                    ),
                    {"tenant_id": TENANT_ID},
                )
            )
            .mappings()
            .one()
        )

    assert row["status"] == "connected"
    assert SECRET not in row["credentials_enc"]
    decrypted = service._secret_box.decrypt(row["credentials_enc"])
    assert json.loads(decrypted)["api_key"] == SECRET
    assert row["capabilities"]["ordering"] is True


async def test_bad_key_is_human_error_without_secret(
    world: tuple[OnboardingService, AsyncEngine],
) -> None:
    service, engine = world

    with pytest.raises(PosConnectionError) as exc:
        await service.connect(TENANT_ID, _request(), FakePos(fail=True))

    assert "Проверьте ключ" in str(exc.value)
    assert SECRET not in str(exc.value)

    async with tenant_transaction(engine, TENANT_ID) as conn:
        count = (await conn.execute(text("select count(*) from pos_connection"))).scalar_one()
    assert count == 0


def test_secret_box_roundtrip_and_invalid_token() -> None:
    box = SecretBox(Fernet.generate_key().decode("ascii"))
    token = box.encrypt("secret")

    assert box.decrypt(token) == "secret"
    assert "secret" not in token

    with pytest.raises(OnboardingError):
        box.decrypt("not-a-token")


def test_secret_box_requires_env(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.tenancy import settings as settings_module

    class EmptySettings:
        class secret_key:
            @staticmethod
            def get_secret_value() -> str:
                return ""

    monkeypatch.setattr(settings_module, "get_tenancy_settings", lambda: EmptySettings())

    with pytest.raises(OnboardingNotConfigured):
        get_secret_box()
