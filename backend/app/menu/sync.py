"""Синк меню и стоп-листа из POS.

Идемпотентность держится на UNIQUE ``(tenant_id, venue_id, pos_id)``:
повторный синк обновляет строку, а не создаёт вторую. Фото и НТИН, которых
POS не прислал, не затираются — ``coalesce(excluded.x, menu_item.x)``.

Гость читает меню из БД без кэша, поэтому изменение цены видно на следующем
чтении. Позиция в стоп-листе или неактивная не попадает в публичное меню и
не проходит ``is_item_orderable``.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction
from app.pos.dto import PosMenu
from app.pos.port import PosPort


@dataclass(frozen=True, slots=True)
class SyncResult:
    categories: int
    items: int


@dataclass(frozen=True, slots=True)
class GuestMenuItem:
    """Белый список полей для гостя: без NTIN, cost и внутренних id."""

    pos_id: str
    name: str
    description: str | None
    price: Decimal
    currency: str
    photo_key: str | None
    category: str | None = None
    category_sort: int = 0


class MenuSyncService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def sync(
        self,
        tenant_id: uuid.UUID,
        venue_id: uuid.UUID,
        adapter: PosPort,
    ) -> SyncResult:
        menu: PosMenu = await adapter.pull_menu()

        async with tenant_transaction(self._engine, tenant_id) as conn:
            category_ids: dict[str, uuid.UUID] = {}
            for category in menu.categories:
                row = (
                    await conn.execute(
                        text(
                            """
                            insert into menu_category
                              (tenant_id, venue_id, pos_id, name, sort_order, is_active)
                            values
                              (:tenant_id, :venue_id, :pos_id, :name, :sort_order, :is_active)
                            on conflict (tenant_id, venue_id, pos_id) do update
                              set name = excluded.name,
                                  sort_order = excluded.sort_order,
                                  is_active = excluded.is_active
                            returning id
                            """
                        ),
                        {
                            "tenant_id": tenant_id,
                            "venue_id": venue_id,
                            "pos_id": category.pos_id,
                            "name": category.name,
                            "sort_order": category.sort_order,
                            "is_active": category.is_active,
                        },
                    )
                ).scalar_one()
                category_ids[category.pos_id] = row

            for item in menu.items:
                category_id = category_ids.get(item.category_pos_id or "")
                await conn.execute(
                    text(
                        """
                        insert into menu_item
                          (tenant_id, venue_id, category_id, pos_id, name, description,
                           price, currency, ntin, photo_key, is_stop_list, is_active)
                        values
                          (:tenant_id, :venue_id, :category_id, :pos_id, :name, :description,
                           :price, :currency, :ntin, :photo_key, :is_stop_list, :is_active)
                        on conflict (tenant_id, venue_id, pos_id) do update
                          set category_id = excluded.category_id,
                              name = excluded.name,
                              description = excluded.description,
                              price = excluded.price,
                              currency = excluded.currency,
                              ntin = coalesce(excluded.ntin, menu_item.ntin),
                              photo_key = coalesce(excluded.photo_key, menu_item.photo_key),
                              is_stop_list = excluded.is_stop_list,
                              is_active = excluded.is_active
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "venue_id": venue_id,
                        "category_id": category_id,
                        "pos_id": item.pos_id,
                        "name": item.name,
                        "description": item.description,
                        "price": item.price,
                        "currency": item.currency,
                        "ntin": item.ntin,
                        "photo_key": item.photo_key,
                        "is_stop_list": item.is_stop_list,
                        "is_active": item.is_active,
                    },
                )

        return SyncResult(categories=len(menu.categories), items=len(menu.items))

    async def get_public_menu(
        self,
        tenant_id: uuid.UUID,
        venue_id: uuid.UUID,
    ) -> tuple[GuestMenuItem, ...]:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            """
                            select m.pos_id, m.name, m.description, m.price, m.currency,
                                   m.photo_key, c.name as category,
                                   coalesce(c.sort_order, 0) as category_sort
                            from menu_item m
                            left join menu_category c on c.id = m.category_id
                            where m.venue_id = :venue_id
                              and m.is_active = true
                              and m.is_stop_list = false
                            order by coalesce(c.sort_order, 0), m.name
                            """
                        ),
                        {"venue_id": venue_id},
                    )
                )
                .mappings()
                .all()
            )

        return tuple(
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
        )

    async def is_item_orderable(
        self,
        tenant_id: uuid.UUID,
        venue_id: uuid.UUID,
        pos_id: str,
    ) -> bool:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            return bool(
                (
                    await conn.execute(
                        text(
                            """
                            select exists (
                              select 1
                              from menu_item
                              where venue_id = :venue_id
                                and pos_id = :pos_id
                                and is_active = true
                                and is_stop_list = false
                            )
                            """
                        ),
                        {"venue_id": venue_id, "pos_id": pos_id},
                    )
                ).scalar_one()
            )
