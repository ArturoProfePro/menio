"""Seed тенанта из tenants/<slug>/tenant.json.

Идемпотентно: tenant/venue/categories/items/tables/theme/staff обновляются
по естественным ключам. Это data-driven white-label, без форка приложения.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import get_settings
from app.core.tenancy.context import tenant_transaction
from app.tenancy.passwords import hash_password

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FILE = ROOT / "tenants" / "aurum" / "tenant.json"


def _id(namespace: uuid.UUID, value: str) -> uuid.UUID:
    return uuid.uuid5(namespace, value)


async def seed_tenant(engine: AsyncEngine, path: Path) -> dict[str, int]:
    config = json.loads(path.read_text(encoding="utf-8"))
    slug = str(config["slug"])
    namespace = uuid.uuid5(uuid.NAMESPACE_URL, f"https://menio.local/tenants/{slug}")
    tenant_id = _id(namespace, "tenant")
    venue_id = _id(namespace, "venue")

    async with tenant_transaction(engine, tenant_id) as conn:
        await conn.execute(
            text(
                """
                insert into tenant (id, slug, name, status)
                values (:id, :slug, :name, 'active')
                on conflict (id) do update
                  set slug = excluded.slug, name = excluded.name, status = 'active'
                """
            ),
            {"id": tenant_id, "slug": slug, "name": config["name"]},
        )
        venue = config["venue"]
        await conn.execute(
            text(
                """
                insert into venue (id, tenant_id, name, address, timezone, currency)
                values (:id, :tenant_id, :name, :address, :timezone, :currency)
                on conflict (id) do update
                  set name = excluded.name, address = excluded.address,
                      timezone = excluded.timezone, currency = excluded.currency
                """
            ),
            {
                "id": venue_id,
                "tenant_id": tenant_id,
                "name": venue["name"],
                "address": venue.get("address"),
                "timezone": venue.get("timezone", "Asia/Almaty"),
                "currency": venue.get("currency", "KZT"),
            },
        )

        for index, category in enumerate(config["categories"], start=1):
            await conn.execute(
                text(
                    """
                    insert into menu_category
                      (id, tenant_id, venue_id, pos_id, name, sort_order, is_active)
                    values (:id, :tenant_id, :venue_id, :pos_id, :name, :sort_order, true)
                    on conflict (tenant_id, venue_id, pos_id) do update
                      set name = excluded.name, sort_order = excluded.sort_order,
                          is_active = true
                    """
                ),
                {
                    "id": _id(namespace, f"category:{category['pos_id']}"),
                    "tenant_id": tenant_id,
                    "venue_id": venue_id,
                    "pos_id": category["pos_id"],
                    "name": category["name"],
                    "sort_order": index,
                },
            )

        for index in range(1, 21):
            await conn.execute(
                text(
                    """
                    insert into dining_table
                      (id, tenant_id, venue_id, label, seats, is_active)
                    values (:id, :tenant_id, :venue_id, :label, 4, true)
                    on conflict (id) do update
                      set label = excluded.label, seats = excluded.seats,
                          is_active = true
                    """
                ),
                {
                    "id": _id(namespace, f"table:{index}"),
                    "tenant_id": tenant_id,
                    "venue_id": venue_id,
                    "label": str(index),
                },
            )

        category_ids: dict[str, uuid.UUID] = {}
        categories = (
            await conn.execute(
                text("select pos_id, id from menu_category where venue_id = :venue_id"),
                {"venue_id": venue_id},
            )
        ).all()
        category_ids = {str(pos_id): category_id for pos_id, category_id in categories}

        for item in config["items"]:
            await conn.execute(
                text(
                    """
                    insert into menu_item
                      (id, tenant_id, venue_id, category_id, pos_id, name, description,
                       price, currency, ntin, photo_key, is_stop_list, is_active)
                    values
                      (:id, :tenant_id, :venue_id, :category_id, :pos_id, :name,
                       :description, :price, :currency, :ntin, :photo_key, false, true)
                    on conflict (tenant_id, venue_id, pos_id) do update
                      set category_id = excluded.category_id,
                          name = excluded.name,
                          description = excluded.description,
                          price = excluded.price,
                          currency = excluded.currency,
                          ntin = coalesce(excluded.ntin, menu_item.ntin),
                          photo_key = coalesce(excluded.photo_key, menu_item.photo_key),
                          is_stop_list = false,
                          is_active = true
                    """
                ),
                {
                    "id": _id(namespace, f"item:{item['pos_id']}"),
                    "tenant_id": tenant_id,
                    "venue_id": venue_id,
                    "category_id": category_ids.get(item["category"]),
                    "pos_id": item["pos_id"],
                    "name": item["name"],
                    "description": item.get("description"),
                    "price": item["price"],
                    "currency": item.get("currency", "KZT"),
                    "ntin": item.get("ntin"),
                    "photo_key": item.get("photo_key"),
                },
            )

        theme = config["theme"]
        await conn.execute(
            text(
                """
                insert into theme (id, tenant_id, version, tokens, blocks, status)
                values (:id, :tenant_id, 1, cast(:tokens as jsonb),
                        cast(:blocks as jsonb), 'published')
                on conflict (tenant_id, version) do update
                  set tokens = excluded.tokens, blocks = excluded.blocks,
                      status = 'published'
                """
            ),
            {
                "id": _id(namespace, "theme:1"),
                "tenant_id": tenant_id,
                "tokens": json.dumps(theme["tokens"], ensure_ascii=False),
                "blocks": json.dumps(theme["blocks"], ensure_ascii=False),
            },
        )

        owner = config["owner"]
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
                "tenant_id": tenant_id,
                "email": owner["email"],
                "password_hash": hash_password(owner["password"]),
            },
        )

        counts = {}
        for table in ("tenant", "venue", "dining_table", "menu_category", "menu_item", "theme", "staff"):
            counts[table] = (await conn.execute(text(f"select count(*) from {table}"))).scalar_one()

    return counts


async def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    args = parser.parse_args()

    engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
    try:
        counts = await seed_tenant(engine, args.file)
        print(json.dumps(counts, ensure_ascii=False))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
