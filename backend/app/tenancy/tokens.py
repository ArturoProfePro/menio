"""Access/refresh токены стаффа.

Формат внутренний: ``base64url(payload)``.``base64url(HMAC-SHA256)``.
Секрет — производный от ``MENIO_TENANT_TOKEN_SECRET`` (домен-разделение),
поэтому tenant-токен нельзя предъявить как staff-токен и наоборот.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from dataclasses import dataclass

from app.core.tenancy.settings import get_tenancy_settings

ACCESS = "access"
REFRESH = "refresh"
MAX_TOKEN_LENGTH = 4096
MIN_SECRET_LENGTH = 16
STAFF_SECRET_CONTEXT = b"menio/staff-token/v1"


class InvalidStaffToken(Exception):
    """Токен повреждён, подделан, истёк или имеет не тот тип."""


class StaffAuthNotConfigured(RuntimeError):
    """Секрет токена не задан — аутентификация не может работать."""


@dataclass(frozen=True, slots=True)
class StaffIdentity:
    staff_id: uuid.UUID
    tenant_id: uuid.UUID
    role: str
    venue_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class StaffPrincipal:
    staff_id: uuid.UUID
    tenant_id: uuid.UUID
    role: str
    venue_id: uuid.UUID | None
    jti: str
    expires_at: int


@dataclass(frozen=True, slots=True)
class IssuedToken:
    token: str
    principal: StaffPrincipal


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


@dataclass(frozen=True, slots=True)
class StaffTokenCodec:
    secret: bytes
    access_ttl_seconds: int = 900
    refresh_ttl_seconds: int = 30 * 24 * 3600

    def __post_init__(self) -> None:
        if len(self.secret) < MIN_SECRET_LENGTH:
            raise ValueError(f"секрет токена короче {MIN_SECRET_LENGTH} байт")
        if self.access_ttl_seconds <= 0 or self.refresh_ttl_seconds <= 0:
            raise ValueError("ttl токена должен быть больше нуля")

    def issue_access(self, identity: StaffIdentity, *, now: int | None = None) -> IssuedToken:
        return self._issue(identity, ACCESS, self.access_ttl_seconds, now)

    def issue_refresh(self, identity: StaffIdentity, *, now: int | None = None) -> IssuedToken:
        return self._issue(identity, REFRESH, self.refresh_ttl_seconds, now)

    def verify(
        self,
        token: str,
        *,
        expected_type: str,
        now: int | None = None,
    ) -> StaffPrincipal:
        if not token or len(token) > MAX_TOKEN_LENGTH:
            raise InvalidStaffToken("пустой или слишком длинный токен")

        body, separator, signature = token.partition(".")
        if not separator or not body or not signature:
            raise InvalidStaffToken("неверный формат токена")

        try:
            body_bytes = body.encode("ascii")
        except UnicodeEncodeError as exc:
            raise InvalidStaffToken("неверный формат токена") from exc

        expected = hmac.new(self.secret, body_bytes, hashlib.sha256).digest()
        try:
            provided = _b64decode(signature)
        except ValueError as exc:
            raise InvalidStaffToken("неверная подпись") from exc
        if not hmac.compare_digest(expected, provided):
            raise InvalidStaffToken("неверная подпись")

        try:
            payload = json.loads(_b64decode(body))
        except ValueError as exc:
            raise InvalidStaffToken("неверный payload") from exc
        if not isinstance(payload, dict):
            raise InvalidStaffToken("неверный payload")

        current = int(time.time() if now is None else now)
        expires_at = payload.get("exp")
        if not isinstance(expires_at, int) or expires_at <= current:
            raise InvalidStaffToken("токен истёк")
        if payload.get("type") != expected_type:
            raise InvalidStaffToken("неверный тип токена")

        try:
            staff_id = uuid.UUID(str(payload["sub"]))
            tenant_id = uuid.UUID(str(payload["tenant_id"]))
            role = str(payload["role"])
            venue_id = _optional_uuid(payload.get("venue_id"))
            jti = str(payload["jti"])
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidStaffToken("неверный payload") from exc

        if not role or not jti:
            raise InvalidStaffToken("неверный payload")

        return StaffPrincipal(
            staff_id=staff_id,
            tenant_id=tenant_id,
            role=role,
            venue_id=venue_id,
            jti=jti,
            expires_at=expires_at,
        )

    def _issue(
        self,
        identity: StaffIdentity,
        token_type: str,
        ttl_seconds: int,
        now: int | None,
    ) -> IssuedToken:
        issued_at = int(time.time() if now is None else now)
        expires_at = issued_at + ttl_seconds
        jti = secrets.token_urlsafe(16)
        payload: dict[str, object] = {
            "sub": str(identity.staff_id),
            "tenant_id": str(identity.tenant_id),
            "role": identity.role,
            "type": token_type,
            "jti": jti,
            "iat": issued_at,
            "exp": expires_at,
        }
        if identity.venue_id is not None:
            payload["venue_id"] = str(identity.venue_id)

        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        body = _b64encode(raw)
        signature = hmac.new(self.secret, body.encode("ascii"), hashlib.sha256).digest()
        principal = StaffPrincipal(
            staff_id=identity.staff_id,
            tenant_id=identity.tenant_id,
            role=identity.role,
            venue_id=identity.venue_id,
            jti=jti,
            expires_at=expires_at,
        )
        return IssuedToken(token=f"{body}.{_b64encode(signature)}", principal=principal)


def _optional_uuid(value: object) -> uuid.UUID | None:
    if value is None:
        return None
    return uuid.UUID(str(value))


def get_staff_token_codec() -> StaffTokenCodec:
    settings = get_tenancy_settings()
    base_secret = settings.tenant_token_secret.get_secret_value()
    if not base_secret:
        raise StaffAuthNotConfigured("MENIO_TENANT_TOKEN_SECRET не задан")
    secret = hmac.new(base_secret.encode("utf-8"), STAFF_SECRET_CONTEXT, hashlib.sha256).digest()
    return StaffTokenCodec(secret=secret)
