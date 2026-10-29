"""Seed демо-тенанта: точка, 20 столов, 4 категории, 40 блюд, 2 темы.

Скрипт идемпотентен: все id детерминированы через uuid5, вставки идут через
``on conflict``. Повторный запуск не создаёт дублей и не меняет количество
строк. Доменные вставки выполняются в ``tenant_transaction`` — то есть под
RLS-контекстом демо-тенанта, а не в обход политик.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import asdict, dataclass
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import get_settings
from app.core.tenancy.context import tenant_transaction
from app.tenancy.passwords import hash_password

SEED_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://menio.local/seed/demo")
DEMO_TENANT_ID = uuid.uuid5(SEED_NAMESPACE, "tenant")
DEMO_VENUE_ID = uuid.uuid5(SEED_NAMESPACE, "venue")
DEMO_SLUG = "demo"

CATEGORY_NAMES = ("Салаты", "Супы", "Горячее", "Десерты")
TABLE_COUNT = 20
DISH_COUNT = 40
THEME_COUNT = 2


@dataclass(frozen=True, slots=True)
class SeedResult:
    tenants: int
    venues: int
    tables: int
    categories: int
    dishes: int
    themes: int


def _category_id(index: int) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, f"category:{index}")


def _table_id(index: int) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, f"table:{index}")


def _dish_id(index: int) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, f"dish:{index}")


def _theme_id(version: int) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, f"theme:{version}")


def _theme_payload(version: int) -> tuple[str, str]:
    if version == 1:
        tokens = {
            "color.bg": "#0f0e0c",
            "color.surface": "#1a1815",
            "color.accent": "#c8a96a",
            "color.text": "#f4efe6",
            "font.display": "Cormorant Garamond",
            "font.body": "Inter",
            "radius.card": "18px",
            "density": "comfortable",
        }
        blocks = {"sections": ["hero", "categories", "menu", "contacts"]}
    else:
        tokens = {
            "color.bg": "#ffffff",
            "color.surface": "#f5f5f5",
            "color.accent": "#1f6feb",
            "color.text": "#141414",
            "font.display": "Inter",
            "font.body": "Inter",
            "radius.card": "8px",
            "density": "compact",
        }
        blocks = {"sections": ["hero", "featured", "menu", "contacts"]}
    return json.dumps(tokens, ensure_ascii=False), json.dumps(blocks, ensure_ascii=False)


async def seed_demo(engine: AsyncEngine) -> SeedResult:
    async with tenant_transaction(engine, DEMO_TENANT_ID) as conn:
        await conn.execute(
            text(
                """
                insert into tenant (id, slug, name, status)
                values (:id, :slug, :name, 'active')
                on conflict (id) do update
                  set slug = excluded.slug, name = excluded.name, status = 'active'
                """
            ),
            {"id": DEMO_TENANT_ID, "slug": DEMO_SLUG, "name": "Демо Ресторан"},
        )
        await conn.execute(
            text(
                """
                insert into venue (id, tenant_id, name, address, timezone, currency)
                values (:id, :tenant_id, :name, :address, 'Asia/Almaty', 'KZT')
                on conflict (id) do update
                  set name = excluded.name,
                      address = excluded.address,
                      timezone = excluded.timezone,
                      currency = excluded.currency
                """
            ),
            {
                "id": DEMO_VENUE_ID,
                "tenant_id": DEMO_TENANT_ID,
                "name": "Демо на Абая",
                "address": "Алматы, пр. Абая, 1",
            },
        )

        for index, name in enumerate(CATEGORY_NAMES, start=1):
            await conn.execute(
                text(
                    """
                    insert into menu_category
                      (id, tenant_id, venue_id, pos_id, name, sort_order, is_active)
                    values (:id, :tenant_id, :venue_id, :pos_id, :name, :sort_order, true)
                    on conflict (id) do update
                      set name = excluded.name,
                          sort_order = excluded.sort_order,
                          is_active = true
                    """
                ),
                {
                    "id": _category_id(index),
                    "tenant_id": DEMO_TENANT_ID,
                    "venue_id": DEMO_VENUE_ID,
                    "pos_id": f"demo-cat-{index}",
                    "name": name,
                    "sort_order": index,
                },
            )

        for index in range(1, TABLE_COUNT + 1):
            seats = 2 if index <= 6 else 4 if index <= 16 else 6
            await conn.execute(
                text(
                    """
                    insert into dining_table
                      (id, tenant_id, venue_id, label, seats, is_active)
                    values (:id, :tenant_id, :venue_id, :label, :seats, true)
                    on conflict (id) do update
                      set label = excluded.label,
                          seats = excluded.seats,
                          is_active = true
                    """
                ),
                {
                    "id": _table_id(index),
                    "tenant_id": DEMO_TENANT_ID,
                    "venue_id": DEMO_VENUE_ID,
                    "label": str(index),
                    "seats": seats,
                },
            )

        for index in range(1, DISH_COUNT + 1):
            price = Decimal("900.00") + Decimal(index) * Decimal("50.00")
            ntin = None if index % 10 == 0 else f"NTIN{index:08d}"
            await conn.execute(
                text(
                    """
                    insert into menu_item
                      (id, tenant_id, venue_id, category_id, pos_id, name,
                       description, price, currency, ntin, is_stop_list, is_active)
                    values
                      (:id, :tenant_id, :venue_id, :category_id, :pos_id, :name,
                       :description, :price, 'KZT', :ntin, false, true)
                    on conflict (id) do update
                      set category_id = excluded.category_id,
                          name = excluded.name,
                          description = excluded.description,
                          price = excluded.price,
                          ntin = excluded.ntin,
                          is_stop_list = false,
                          is_active = true
                    """
                ),
                {
                    "id": _dish_id(index),
                    "tenant_id": DEMO_TENANT_ID,
                    "venue_id": DEMO_VENUE_ID,
                    "category_id": _category_id((index - 1) % len(CATEGORY_NAMES) + 1),
                    "pos_id": f"demo-dish-{index:02d}",
                    "name": f"Блюдо {index:02d}",
                    "description": f"Демо-позиция {index} для проверки меню",
                    "price": price,
                    "ntin": ntin,
                },
            )

        for version in range(1, THEME_COUNT + 1):
            tokens, blocks = _theme_payload(version)
            await conn.execute(
                text(
                    """
                    insert into theme
                      (id, tenant_id, version, tokens, blocks, status)
                    values
                      (:id, :tenant_id, :version, cast(:tokens as jsonb),
                       cast(:blocks as jsonb), 'published')
                    on conflict (tenant_id, version) do update
                      set tokens = excluded.tokens,
                          blocks = excluded.blocks,
                          status = 'published'
                    """
                ),
                {
                    "id": _theme_id(version),
                    "tenant_id": DEMO_TENANT_ID,
                    "version": version,
                    "tokens": tokens,
                    "blocks": blocks,
                },
            )

        await conn.execute(
            text(
                """
                insert into staff (tenant_id, email, password_hash, role)
                values (:tenant_id, :email, :password_hash, 'owner')
                on conflict (tenant_id, email) do update
                  set password_hash = excluded.password_hash, role = 'owner'
                """
            ),
            {
                "tenant_id": DEMO_TENANT_ID,
                "email": "owner@demo.test",
                "password_hash": hash_password("demo"),
            },
        )

        counts = {}
        for name in ("tenant", "venue", "dining_table", "menu_category", "menu_item", "theme"):
            counts[name] = (await conn.execute(text(f"select count(*) from {name}"))).scalar_one()

    return SeedResult(
        tenants=counts["tenant"],
        venues=counts["venue"],
        tables=counts["dining_table"],
        categories=counts["menu_category"],
        dishes=counts["menu_item"],
        themes=counts["theme"],
    )


async def main() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        result = await seed_demo(engine)
        print(json.dumps(asdict(result), ensure_ascii=False))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
