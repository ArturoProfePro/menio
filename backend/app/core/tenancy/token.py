"""Подписанный tenant-токен.

Формат внутренний и не является публичным контрактом: ``base64url(payload)``
точка ``base64url(HMAC-SHA256)``. A-06 добавит staff-сессии и роли поверх этого
же резолвера; менять формат можно, пока он не опубликован.

Секрет берётся только из окружения (``MENIO_TENANT_TOKEN_SECRET``). Пустой
секрет — ошибка конфигурации, а не «пускать всех»: fail closed.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass

from app.core.tenancy.context import TenantContext
from app.core.tenancy.settings import get_tenancy_settings

MAX_TOKEN_LENGTH = 4096
MIN_SECRET_LENGTH = 16


class InvalidTenantToken(Exception):
    """Токен отсутствует, повреждён, подделан или истёк."""


class TenantAuthNotConfigured(RuntimeError):
    """Секрет токена не задан — аутентификация не может работать."""


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


@dataclass(frozen=True, slots=True)
class TenantTokenCodec:
    """Выпускает и проверяет tenant-токены."""

    secret: bytes
    ttl_seconds: int = 3600

    def __post_init__(self) -> None:
        if len(self.secret) < MIN_SECRET_LENGTH:
            raise ValueError(f"секрет токена короче {MIN_SECRET_LENGTH} байт")
        if self.ttl_seconds <= 0:
            raise ValueError("ttl_seconds должен быть больше нуля")

    def issue(self, context: TenantContext, *, now: int | None = None) -> str:
        issued_at = int(time.time() if now is None else now)
        payload: dict[str, object] = {
            "tenant_id": str(context.tenant_id),
            "exp": issued_at + self.ttl_seconds,
        }
        if context.venue_id is not None:
            payload["venue_id"] = str(context.venue_id)
        if context.actor_id is not None:
            payload["actor_id"] = str(context.actor_id)

        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        body = _b64encode(raw)
        signature = hmac.new(self.secret, body.encode("ascii"), hashlib.sha256).digest()
        return f"{body}.{_b64encode(signature)}"

    def verify(self, token: str, *, now: int | None = None) -> TenantContext:
        if not token or len(token) > MAX_TOKEN_LENGTH:
            raise InvalidTenantToken("пустой или слишком длинный токен")

        body, separator, signature = token.partition(".")
        if not separator or not body or not signature:
            raise InvalidTenantToken("неверный формат токена")

        try:
            body_bytes = body.encode("ascii")
        except UnicodeEncodeError as exc:
            raise InvalidTenantToken("неверный формат токена") from exc

        expected = hmac.new(self.secret, body_bytes, hashlib.sha256).digest()
        try:
            provided = _b64decode(signature)
        except ValueError as exc:
            raise InvalidTenantToken("неверная подпись") from exc
        if not hmac.compare_digest(expected, provided):
            raise InvalidTenantToken("неверная подпись")

        try:
            payload = json.loads(_b64decode(body))
        except ValueError as exc:
            raise InvalidTenantToken("неверный payload") from exc
        if not isinstance(payload, dict):
            raise InvalidTenantToken("неверный payload")

        expires_at = payload.get("exp")
        if not isinstance(expires_at, int) or expires_at < int(time.time() if now is None else now):
            raise InvalidTenantToken("токен истёк")

        try:
            tenant_id = uuid.UUID(str(payload["tenant_id"]))
            venue_id = _optional_uuid(payload.get("venue_id"))
            actor_id = _optional_uuid(payload.get("actor_id"))
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidTenantToken("неверный tenant_id") from exc

        return TenantContext(tenant_id=tenant_id, venue_id=venue_id, actor_id=actor_id)


def _optional_uuid(value: object) -> uuid.UUID | None:
    if value is None:
        return None
    return uuid.UUID(str(value))


def get_tenant_token_codec() -> TenantTokenCodec:
    settings = get_tenancy_settings()
    secret = settings.tenant_token_secret.get_secret_value()
    if not secret:
        raise TenantAuthNotConfigured("MENIO_TENANT_TOKEN_SECRET не задан")
    return TenantTokenCodec(secret=secret.encode("utf-8"), ttl_seconds=settings.tenant_token_ttl_seconds)
