"""Чтение публичного меню: белый список полей для гостя.

Без NTIN, закупочной цены и внутренних id — только то, что видно на экране.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


class MenuRepository:
    async def public_items(self, conn: AsyncConnection, venue_id: uuid.UUID) -> list[Any]:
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
        return list(rows)

    async def item_exists(self, conn: AsyncConnection, venue_id: uuid.UUID, pos_id: str) -> bool:
        result = await conn.execute(
            text(
                """
                select exists (
                  select 1 from menu_item
                  where venue_id = :venue_id
                    and pos_id = :pos_id
                    and is_active = true
                    and is_stop_list = false
                )
                """
            ),
            {"venue_id": venue_id, "pos_id": pos_id},
        )
        return bool(result.scalar_one())
