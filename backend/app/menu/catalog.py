"""Публичный каталог для гостя: тенант, точка, тема, меню.

Роут только валидирует вход и превращает доменные ошибки в HTTP-коды. Все
запросы — здесь, под RLS-контекстом тенанта.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.errors import TenantNotFound, VenueNotFound
from app.core.tenancy.context import tenant_transaction
from app.menu.repository import MenuRepository
from app.menu.sync import GuestMenuItem
from app.tenancy.repository import TenantRepository


@dataclass(frozen=True, slots=True)
class PublicVenue:
    id: uuid.UUID
    name: str
    address: str | None
    currency: str


@dataclass(frozen=True, slots=True)
class PublicTenantView:
    id: uuid.UUID
    slug: str
    name: str
    venue: PublicVenue
    tokens: dict[str, Any] | None
    blocks: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class PublicMenuView:
    venue_id: uuid.UUID
    items: tuple[GuestMenuItem, ...]


class PublicCatalogService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._tenants = TenantRepository()
        self._menu = MenuRepository()

    async def tenant_id(self, slug: str) -> uuid.UUID:
        """Только идентификатор: для заказа не нужно читать точку и тему."""

        return await self._resolve(slug)

    async def tenant(self, slug: str) -> PublicTenantView:
        tenant_id = await self._resolve(slug)

        async with tenant_transaction(self._engine, tenant_id) as conn:
            tenant = await self._tenants.get(conn, tenant_id)
            venue = await self._tenants.first_venue(conn)
            theme = await self._tenants.published_theme(conn)

        if tenant is None or venue is None:
            raise VenueNotFound(slug)

        return PublicTenantView(
            id=tenant["id"],
            slug=str(tenant["slug"]),
            name=str(tenant["name"]),
            venue=PublicVenue(
                id=venue["id"],
                name=str(venue["name"]),
                address=venue["address"],
                currency=str(venue["currency"]),
            ),
            tokens=theme["tokens"] if theme else None,
            blocks=theme["blocks"] if theme else None,
        )

    async def menu(self, slug: str) -> PublicMenuView:
        tenant_id = await self._resolve(slug)

        async with tenant_transaction(self._engine, tenant_id) as conn:
            venue = await self._tenants.first_venue(conn)
            if venue is None:
                raise VenueNotFound(slug)
            rows = await self._menu.public_items(conn, venue["id"])

        return PublicMenuView(
            venue_id=venue["id"],
            items=tuple(
                GuestMenuItem(
                    pos_id=str(row["pos_id"]),
                    name=str(row["name"]),
                    description=row["description"],
                    price=row["price"],
                    currency=str(row["currency"]),
                    photo_key=row["photo_key"],
                    category=row["category"],
                    category_sort=int(row["category_sort"]),
                )
                for row in rows
            ),
        )

    async def _resolve(self, slug: str) -> uuid.UUID:
        tenant_id = await self._tenants.find_id_by_slug(self._engine, slug.lower())
        if tenant_id is None:
            raise TenantNotFound(slug)
        return tenant_id
