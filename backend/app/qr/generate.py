"""Генерация QR-кодов столов: один PNG на стол + один PDF на все столы.

URL ведёт на гостевой маршрут ``/v/{venue}/{table}``. В C-08 в качестве venue
используется slug тенанта: отдельного slug у точки пока нет. Для одной точки
на тенанта это однозначно; при нескольких точках появится venue.slug.

CLI:
    python -m app.qr.generate --tenant-slug demo --base-url https://demo.menio.kz \
        --out ./qr-codes
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import quote

import qrcode  # type: ignore[import-untyped]
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import get_settings
from app.core.tenancy.context import tenant_transaction
from app.tenancy.repository import find_tenant_id_by_slug


@dataclass(frozen=True, slots=True)
class QrBundle:
    tenant_slug: str
    venue_id: uuid.UUID
    base_url: str
    output_dir: str
    table_labels: tuple[str, ...]
    png_files: tuple[str, ...]
    pdf_file: str


def qr_url(base_url: str, venue_slug: str, table_label: str) -> str:
    return f"{base_url.rstrip('/')}/v/{quote(venue_slug, safe='')}/{quote(table_label, safe='')}"


def _safe_filename(label: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z_-]+", "-", label).strip("-")
    return cleaned or "table"


def generate_for_tables(
    *,
    tenant_slug: str,
    venue_id: uuid.UUID,
    base_url: str,
    table_labels: list[str] | tuple[str, ...],
    output_dir: str | Path,
) -> QrBundle:
    labels = tuple(str(label) for label in table_labels)
    if not labels:
        raise ValueError("нет столов для генерации QR")

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    png_paths: list[Path] = []
    for label in labels:
        image = qrcode.make(qr_url(base_url, tenant_slug, label))
        path = out / f"table-{_safe_filename(label)}.png"
        image.save(path)
        png_paths.append(path)

    images = [Image.open(path).convert("RGB") for path in png_paths]
    pdf_path = out / "tables.pdf"
    first, *rest = images
    first.save(pdf_path, "PDF", save_all=True, append_images=rest, resolution=150.0)

    return QrBundle(
        tenant_slug=tenant_slug,
        venue_id=venue_id,
        base_url=base_url,
        output_dir=str(out),
        table_labels=labels,
        png_files=tuple(str(path) for path in png_paths),
        pdf_file=str(pdf_path),
    )


async def generate_qr_bundle(
    engine: AsyncEngine,
    *,
    tenant_slug: str,
    base_url: str,
    output_dir: str | Path,
    venue_id: uuid.UUID | None = None,
) -> QrBundle:
    tenant_id = await find_tenant_id_by_slug(engine, tenant_slug)
    if tenant_id is None:
        raise ValueError(f"тенант {tenant_slug} не найден")

    async with tenant_transaction(engine, tenant_id) as conn:
        if venue_id is None:
            venue_id = (
                await conn.execute(text("select id from venue order by created_at limit 1"))
            ).scalar_one_or_none()
        else:
            exists = (
                await conn.execute(
                    text("select exists(select 1 from venue where id = :venue_id)"),
                    {"venue_id": venue_id},
                )
            ).scalar_one()
            if not exists:
                venue_id = None

        if venue_id is None:
            raise ValueError("у тенанта нет точки")

        labels = (
            (
                await conn.execute(
                    text(
                        """
                        select label
                        from dining_table
                        where venue_id = :venue_id and is_active = true
                        order by length(label), label
                        """
                    ),
                    {"venue_id": venue_id},
                )
            )
            .scalars()
            .all()
        )

    return generate_for_tables(
        tenant_slug=tenant_slug,
        venue_id=venue_id,
        base_url=base_url,
        table_labels=list(labels),
        output_dir=output_dir,
    )


async def _main() -> None:
    parser = argparse.ArgumentParser(description="menio QR-коды столов")
    parser.add_argument("--tenant-slug", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--out", default="./qr-codes")
    parser.add_argument("--venue-id", type=uuid.UUID, default=None)
    args = parser.parse_args()

    engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
    try:
        bundle = await generate_qr_bundle(
            engine,
            tenant_slug=args.tenant_slug,
            base_url=args.base_url,
            output_dir=args.out,
            venue_id=args.venue_id,
        )
        print(json.dumps(asdict(bundle), ensure_ascii=False, default=str))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
