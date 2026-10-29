"""C-08: QR-коды столов — URL, 20 PNG и один PDF."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from app.qr import generate_for_tables, generate_qr_bundle, qr_url
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("a7000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("a7000000-0000-4000-8000-000000000011")
SLUG = "qr-demo"


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from dining_table where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from venue where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, :slug, 'QR Demo')"),
            {"id": TENANT_ID, "slug": SLUG},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )
        for label in range(1, 21):
            await conn.execute(
                text(
                    """
                    insert into dining_table (tenant_id, venue_id, label)
                    values (:tenant_id, :venue_id, :label)
                    """
                ),
                {"tenant_id": TENANT_ID, "venue_id": VENUE_ID, "label": str(label)},
            )


@pytest.fixture
async def qr_world(engine: AsyncEngine) -> AsyncIterator[AsyncEngine]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield engine
    finally:
        await _cleanup(engine)


def test_qr_url_points_to_guest_route() -> None:
    assert qr_url("https://demo.menio.kz/", SLUG, "7") == "https://demo.menio.kz/v/qr-demo/7"


async def test_20_tables_produce_png_and_one_pdf(
    qr_world: AsyncEngine,
    tmp_path: object,
) -> None:
    bundle = await generate_qr_bundle(
        qr_world,
        tenant_slug=SLUG,
        base_url="https://demo.menio.kz",
        output_dir=tmp_path,
    )

    assert bundle.table_labels == tuple(str(label) for label in range(1, 21))
    assert len(bundle.png_files) == 20
    assert all(len(open(path, "rb").read()) > 100 for path in bundle.png_files)

    pdf = open(bundle.pdf_file, "rb").read()
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_generation_without_tables_is_an_error(tmp_path: object) -> None:
    with pytest.raises(ValueError):
        generate_for_tables(
            tenant_slug=SLUG,
            venue_id=VENUE_ID,
            base_url="https://demo.menio.kz",
            table_labels=[],
            output_dir=tmp_path,
        )


async def test_unknown_tenant_is_an_error(qr_world: AsyncEngine, tmp_path: object) -> None:
    with pytest.raises(ValueError, match="не найден"):
        await generate_qr_bundle(
            qr_world,
            tenant_slug="no-such-tenant",
            base_url="https://demo.menio.kz",
            output_dir=tmp_path,
        )
