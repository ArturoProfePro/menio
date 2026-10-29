"""FastAPI-зависимости auth: кодек, denylist, проверка access-токена."""

from __future__ import annotations

from typing import Annotated

from fastapi import Header, HTTPException, Request, status

from app.tenancy.denylist import InMemoryTokenDenylist, RedisTokenDenylist, TokenDenylist
from app.tenancy.service import AuthService
from app.tenancy.tokens import (
    ACCESS,
    InvalidStaffToken,
    StaffAuthNotConfigured,
    StaffPrincipal,
    StaffTokenCodec,
    get_staff_token_codec,
)

WWW_AUTHENTICATE = {"WWW-Authenticate": "Bearer"}


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid or missing access token",
        headers=WWW_AUTHENTICATE,
    )


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, separator, value = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer":
        return None
    token = value.strip()
    return token or None


def _get_codec(request: Request) -> StaffTokenCodec:
    injected = getattr(request.app.state, "staff_token_codec", None)
    if isinstance(injected, StaffTokenCodec):
        return injected
    try:
        return get_staff_token_codec()
    except StaffAuthNotConfigured as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="authentication is not configured",
        ) from exc


def _get_denylist(request: Request) -> TokenDenylist:
    injected = getattr(request.app.state, "token_denylist", None)
    if injected is not None:
        return injected
    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        return RedisTokenDenylist(redis)
    return InMemoryTokenDenylist()


def get_auth_service(request: Request) -> AuthService:
    return AuthService(
        engine=request.app.state.engine,
        codec=_get_codec(request),
        denylist=_get_denylist(request),
    )


async def require_staff(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> StaffPrincipal:
    token = _extract_bearer(authorization)
    if token is None:
        raise _unauthorized()

    codec = _get_codec(request)
    try:
        principal = codec.verify(token, expected_type=ACCESS)
    except InvalidStaffToken as exc:
        raise _unauthorized() from exc

    if await _get_denylist(request).is_revoked(principal.jti):
        raise _unauthorized()
    return principal
