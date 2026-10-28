"""FastAPI-зависимости: сначала токен, потом соединение.

``get_tenant_connection`` зависит от ``require_tenant_context``, поэтому FastAPI
разрешает контекст раньше и без токена не доходит до ``engine.begin()``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.tenancy.context import TenantContext, tenant_transaction
from app.core.tenancy.token import (
    InvalidTenantToken,
    TenantAuthNotConfigured,
    TenantTokenCodec,
    get_tenant_token_codec,
)

WWW_AUTHENTICATE = {"WWW-Authenticate": "Bearer"}


def _unauthorized() -> HTTPException:
    # Одна общая причина: не подтверждаем, чего именно не хватает — токена,
    # подписи или срока. Клиенту достаточно 401.
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid or missing tenant token",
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


def _get_codec(request: Request) -> TenantTokenCodec:
    injected = getattr(request.app.state, "tenant_token_codec", None)
    if isinstance(injected, TenantTokenCodec):
        return injected
    return get_tenant_token_codec()


async def require_tenant_context(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> TenantContext:
    """Возвращает контекст из проверенного токена или бросает 401."""

    token = _extract_bearer(authorization)
    if token is None:
        raise _unauthorized()

    try:
        codec = _get_codec(request)
    except TenantAuthNotConfigured as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="authentication is not configured",
        ) from exc

    try:
        return codec.verify(token)
    except InvalidTenantToken as exc:
        raise _unauthorized() from exc


async def get_tenant_connection(
    request: Request,
    context: Annotated[TenantContext, Depends(require_tenant_context)],
) -> AsyncIterator[AsyncConnection]:
    """Соединение в транзакции с ``SET LOCAL app.tenant_id``."""

    engine: AsyncEngine = request.app.state.engine
    async with tenant_transaction(engine, context.tenant_id) as conn:
        yield conn
