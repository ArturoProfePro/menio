"""Онбординг POS: проверка ключа, импорт меню, шифрование credentials.

Ключ проверяется первым же pull_menu через адаптер. Секрет шифруется Fernet
(``MENIO_SECRET_KEY``) и попадает только в ``pos_connection.credentials_enc``.
В сообщениях об ошибках и логах секрета нет.
"""

from __future__ import annotations

import json
import uuid

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction
from app.menu import MenuSyncService
from app.menu.cache import MenuCache
from app.pos.port import PosPort

HUMAN_KEY_ERROR = "Не удалось подключиться к POS. Проверьте ключ и адрес."


class OnboardingError(Exception):
    pass


class OnboardingNotConfigured(OnboardingError):
    pass


class PosConnectionError(OnboardingError):
    def __init__(self, message: str = HUMAN_KEY_ERROR) -> None:
        super().__init__(message)


class SecretBox:
    def __init__(self, key: str) -> None:
        try:
            self._fernet = Fernet(key.encode("utf-8"))
        except (ValueError, TypeError) as exc:
            raise OnboardingNotConfigured("MENIO_SECRET_KEY имеет неверный формат") from exc

    def encrypt(self, value: str) -> str:
        return self._fernet.encrypt(value.encode("utf-8")).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            return self._fernet.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise OnboardingError("не удалось расшифровать credentials POS") from exc


def get_secret_box() -> SecretBox:
    from app.core.tenancy.settings import get_tenancy_settings

    key = get_tenancy_settings().secret_key.get_secret_value()
    if not key:
        raise OnboardingNotConfigured("MENIO_SECRET_KEY не задан")
    return SecretBox(key)


class PosCredentials(BaseModel):
    api_key: SecretStr = Field(min_length=1)
    base_url: str = Field(min_length=1, max_length=2048)
    login: str | None = Field(default=None, max_length=255)

    def secret_payload(self) -> dict[str, str | None]:
        return {
            "api_key": self.api_key.get_secret_value(),
            "base_url": self.base_url,
            "login": self.login,
        }


class ConnectRequest(BaseModel):
    provider: str = Field(pattern=r"^(poster|iiko)$")
    venue_id: uuid.UUID
    credentials: PosCredentials


class OnboardingResult(BaseModel):
    provider: str
    status: str
    categories: int
    items: int
    message: str


class OnboardingService:
    def __init__(
        self,
        engine: AsyncEngine,
        secret_box: SecretBox,
        cache: MenuCache | None = None,
    ) -> None:
        self._engine = engine
        self._secret_box = secret_box
        self._menu = MenuSyncService(engine, cache)

    async def connect(
        self,
        tenant_id: uuid.UUID,
        request: ConnectRequest,
        adapter: PosPort,
    ) -> OnboardingResult:
        try:
            sync = await self._menu.sync(tenant_id, request.venue_id, adapter)
        except Exception as exc:
            # Любая ошибка проверки ключа/сети — человеческий текст без секрета.
            raise PosConnectionError() from exc

        encrypted = self._secret_box.encrypt(
            json.dumps(request.credentials.secret_payload(), ensure_ascii=False)
        )
        capabilities = json.dumps(adapter.capabilities.model_dump(), ensure_ascii=False)

        async with tenant_transaction(self._engine, tenant_id) as conn:
            existing = (
                await conn.execute(
                    text(
                        """
                        select id from pos_connection
                        where tenant_id = :tenant_id
                          and venue_id = :venue_id
                          and provider = :provider
                        limit 1
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "venue_id": request.venue_id,
                        "provider": request.provider,
                    },
                )
            ).scalar_one_or_none()

            if existing is None:
                await conn.execute(
                    text(
                        """
                        insert into pos_connection
                          (tenant_id, venue_id, provider, status, credentials_enc, capabilities)
                        values
                          (:tenant_id, :venue_id, :provider, 'connected', :credentials_enc,
                           cast(:capabilities as jsonb))
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "venue_id": request.venue_id,
                        "provider": request.provider,
                        "credentials_enc": encrypted,
                        "capabilities": capabilities,
                    },
                )
            else:
                await conn.execute(
                    text(
                        """
                        update pos_connection
                        set status = 'connected',
                            credentials_enc = :credentials_enc,
                            capabilities = cast(:capabilities as jsonb),
                            updated_at = now()
                        where id = :id
                        """
                    ),
                    {
                        "id": existing,
                        "credentials_enc": encrypted,
                        "capabilities": capabilities,
                    },
                )

        return OnboardingResult(
            provider=request.provider,
            status="connected",
            categories=sync.categories,
            items=sync.items,
            message="POS подключён, меню импортировано",
        )
