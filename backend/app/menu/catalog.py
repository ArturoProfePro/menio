"""Публичный каталог для гостя: тенант, точка, тема, меню.

Роут только валидирует вход и превращает доменные ошибки в HTTP-коды. Все
запросы — здесь, под RLS-контекстом тенанта.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.errors import TenantNotFound, VenueNotFound
from app.core.tenancy.context import tenant_transaction
from app.menu.cache import MenuCache
from app.menu.repository import MenuRepository
from app.menu.sync import GuestMenuItem
from app.tenancy.repository import TenantRepository


class _SlugCache:
    """Локальный кэш slug → tenant_id на процесс.

    Ходить за этой парой в Redis дороже, чем держать её в памяти: значения
    меняются раз в жизни тенанта. TTL страхует от переименования, размер
    ограничен, чтобы не течь на потоке случайных slug.
    """

    def __init__(self, ttl: float = 60.0, limit: int = 4096) -> None:
        self._ttl = ttl
        self._limit = limit
        self._items: dict[str, tuple[uuid.UUID, float]] = {}

    def get(self, slug: str) -> uuid.UUID | None:
        item = self._items.get(slug)
        if item is None:
            return None
        tenant_id, expires_at = item
        if expires_at < time.monotonic():
            self._items.pop(slug, None)
            return None
        return tenant_id

    def put(self, slug: str, tenant_id: uuid.UUID) -> None:
        if len(self._items) >= self._limit:
            self._items.clear()
        self._items[slug] = (tenant_id, time.monotonic() + self._ttl)


_slug_cache = _SlugCache()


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
    def __init__(self, engine: AsyncEngine, cache: MenuCache | None = None) -> None:
        self._engine = engine
        self._tenants = TenantRepository()
        self._menu = MenuRepository()
        self._cache = cache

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

        if self._cache is not None:
            cached = await self._cache.get(tenant_id)
            if cached is not None:
                return PublicMenuView(
                    venue_id=uuid.UUID(str(cached["venue_id"])),
                    items=tuple(
                        GuestMenuItem(
                            pos_id=str(item["pos_id"]),
                            name=str(item["name"]),
                            description=item["description"],
                            price=Decimal(str(item["price"])),
                            currency=str(item["currency"]),
                            photo_key=item["photo_key"],
                            category=item["category"],
                            category_sort=int(item["category_sort"]),
                        )
                        for item in cached["items"]
                    ),
                )

        async with tenant_transaction(self._engine, tenant_id) as conn:
            venue = await self._tenants.first_venue(conn)
            if venue is None:
                raise VenueNotFound(slug)
            rows = await self._menu.public_items(conn, venue["id"])

        view = PublicMenuView(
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

        if self._cache is not None:
            await self._cache.set(
                tenant_id,
                {
                    "venue_id": str(view.venue_id),
                    "items": [
                        {
                            "pos_id": item.pos_id,
                            "name": item.name,
                            "description": item.description,
                            "price": str(item.price),
                            "currency": item.currency,
                            "photo_key": item.photo_key,
                            "category": item.category,
                            "category_sort": item.category_sort,
                        }
                        for item in view.items
                    ],
                },
            )
        return view

    async def _resolve(self, slug: str) -> uuid.UUID:
        key = slug.lower()

        cached_id = _slug_cache.get(key)
        if cached_id is not None:
            return cached_id

        tenant_id = await self._tenants.find_id_by_slug(self._engine, key)
        if tenant_id is None:
            raise TenantNotFound(slug)

        _slug_cache.put(key, tenant_id)
        return tenant_id
