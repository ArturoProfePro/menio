"""Домен auth: логин, ротация refresh, logout, список доступных точек."""

from __future__ import annotations

import time
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction
from app.tenancy.denylist import TokenDenylist
from app.tenancy.passwords import verify_password
from app.tenancy.repository import find_tenant_id_by_slug
from app.tenancy.schemas import LoginRequest, TokenPair, VenueOut
from app.tenancy.tokens import (
    REFRESH,
    InvalidStaffToken,
    IssuedToken,
    StaffIdentity,
    StaffPrincipal,
    StaffTokenCodec,
)


class AuthenticationFailed(Exception):
    """Общая причина отказа: не подтверждаем, что именно неверно."""


@dataclass
class AuthService:
    engine: AsyncEngine
    codec: StaffTokenCodec
    denylist: TokenDenylist

    async def login(self, payload: LoginRequest) -> TokenPair:
        tenant_id = await find_tenant_id_by_slug(self.engine, payload.tenant_slug)
        if tenant_id is None:
            raise AuthenticationFailed

        async with tenant_transaction(self.engine, tenant_id) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """
                            select id, role, venue_id, password_hash
                            from staff
                            where lower(email) = :email
                            limit 1
                            """
                        ),
                        {"email": payload.email},
                    )
                )
                .mappings()
                .first()
            )

        if row is None or not verify_password(payload.password, str(row["password_hash"])):
            raise AuthenticationFailed

        identity = StaffIdentity(
            staff_id=row["id"],
            tenant_id=tenant_id,
            role=str(row["role"]),
            venue_id=row["venue_id"],
        )
        return self._issue_pair(identity)

    async def refresh(self, refresh_token: str) -> TokenPair:
        try:
            principal = self.codec.verify(refresh_token, expected_type=REFRESH)
        except InvalidStaffToken as exc:
            raise AuthenticationFailed from exc
        if await self.denylist.is_revoked(principal.jti):
            raise AuthenticationFailed

        # Ротация: старый refresh больше не примут.
        await self.denylist.revoke(principal.jti, self._remaining_ttl(principal))
        identity = StaffIdentity(
            staff_id=principal.staff_id,
            tenant_id=principal.tenant_id,
            role=principal.role,
            venue_id=principal.venue_id,
        )
        return self._issue_pair(identity)

    async def logout(self, principal: StaffPrincipal, refresh_token: str | None) -> None:
        await self.denylist.revoke(principal.jti, self._remaining_ttl(principal))
        if not refresh_token:
            return
        try:
            refresh_principal = self.codec.verify(refresh_token, expected_type=REFRESH)
        except InvalidStaffToken:
            return
        if (
            refresh_principal.staff_id != principal.staff_id
            or refresh_principal.tenant_id != principal.tenant_id
        ):
            return
        await self.denylist.revoke(refresh_principal.jti, self._remaining_ttl(refresh_principal))

    async def list_venues(self, principal: StaffPrincipal) -> list[VenueOut]:
        async with tenant_transaction(self.engine, principal.tenant_id) as conn:
            if principal.role == "owner":
                rows = (await conn.execute(text("select id, name from venue order by name"))).mappings()
            else:
                if principal.venue_id is None:
                    return []
                rows = (
                    await conn.execute(
                        text("select id, name from venue where id = :venue_id order by name"),
                        {"venue_id": principal.venue_id},
                    )
                ).mappings()

            return [VenueOut(id=row["id"], name=str(row["name"])) for row in rows]

    def _issue_pair(self, identity: StaffIdentity) -> TokenPair:
        access: IssuedToken = self.codec.issue_access(identity)
        refresh: IssuedToken = self.codec.issue_refresh(identity)
        return TokenPair(
            access_token=access.token,
            refresh_token=refresh.token,
            expires_in=self.codec.access_ttl_seconds,
        )

    @staticmethod
    def _remaining_ttl(principal: StaffPrincipal) -> int:
        return max(1, principal.expires_at - int(time.time()))
