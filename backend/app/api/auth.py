"""HTTP-роуты auth и списка точек."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.tenancy.dependencies import get_auth_service, require_staff
from app.tenancy.schemas import LoginRequest, LogoutRequest, RefreshRequest, TokenPair, VenueOut
from app.tenancy.service import AuthenticationFailed, AuthService
from app.tenancy.tokens import StaffPrincipal

WWW_AUTHENTICATE = {"WWW-Authenticate": "Bearer"}

auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
venues_router = APIRouter(prefix="/api/v1/tenancy", tags=["tenancy"])


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid credentials",
        headers=WWW_AUTHENTICATE,
    )


@auth_router.post("/login", response_model=TokenPair)
async def login(
    payload: LoginRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPair:
    try:
        return await service.login(payload)
    except AuthenticationFailed as exc:
        raise _unauthorized() from exc


@auth_router.post("/refresh", response_model=TokenPair)
async def refresh(
    payload: RefreshRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPair:
    try:
        return await service.refresh(payload.refresh_token)
    except AuthenticationFailed as exc:
        raise _unauthorized() from exc


@auth_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: LogoutRequest,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    await service.logout(principal, payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@venues_router.get("/venues", response_model=list[VenueOut])
async def list_venues(
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> list[VenueOut]:
    return await service.list_venues(principal)
