"""C-05: серверная валидация корзины — цена только из БД."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from app.ordering.cart import (
    CartCurrencyMismatch,
    CartItemUnavailable,
    CartLineRequest,
    CartModifiersNotSupported,
    CartRequest,
    CartService,
)
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TENANT_ID = uuid.UUID("e5000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("e5000000-0000-4000-8000-000000000011")


async def _cleanup(engine: AsyncEngine) -> None:
    params = {"tenant_id": TENANT_ID}
    async with engine.begin() as conn:
        await conn.execute(text("delete from menu_item where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from venue where tenant_id = :tenant_id"), params)
        await conn.execute(text("delete from tenant where id = :tenant_id"), params)


async def _seed(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'cart', 'Cart')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :tenant_id, 'Точка')"),
            {"id": VENUE_ID, "tenant_id": TENANT_ID},
        )
        for pos_id, name, price, currency, stop, active in (
            ("p-1", "Плов", "2900.00", "KZT", False, True),
            ("p-2", "Цезарь", "3400.00", "KZT", False, True),
            ("p-stop", "Стоп", "1000.00", "KZT", True, True),
            ("p-inactive", "Скрыт", "1000.00", "KZT", False, False),
            ("p-usd", "USD", "10.00", "USD", False, True),
        ):
            await conn.execute(
                text(
                    """
                    insert into menu_item
                      (tenant_id, venue_id, pos_id, name, price, currency,
                       is_stop_list, is_active)
                    values
                      (:tenant_id, :venue_id, :pos_id, :name, :price, :currency,
                       :stop, :active)
                    """
                ),
                {
                    "tenant_id": TENANT_ID,
                    "venue_id": VENUE_ID,
                    "pos_id": pos_id,
                    "name": name,
                    "price": price,
                    "currency": currency,
                    "stop": stop,
                    "active": active,
                },
            )


@pytest.fixture
async def cart(engine: AsyncEngine) -> AsyncIterator[CartService]:
    await _cleanup(engine)
    await _seed(engine)
    try:
        yield CartService(engine)
    finally:
        await _cleanup(engine)


async def test_client_price_is_ignored(cart: CartService) -> None:
    request = CartRequest(
        lines=[
            CartLineRequest(
                pos_id="p-1",
                quantity=2,
                client_unit_price=Decimal("1.00"),
            )
        ]
    )

    result = await cart.validate(TENANT_ID, VENUE_ID, request)

    assert result.lines[0].unit_price == Decimal("2900.00")
    assert result.lines[0].line_total == Decimal("5800.00")
    assert result.total == Decimal("5800.00")
    assert result.currency == "KZT"


async def test_multiple_lines_are_summed_from_db_prices(cart: CartService) -> None:
    request = CartRequest(
        lines=[
            CartLineRequest(pos_id="p-1", quantity=1),
            CartLineRequest(pos_id="p-2", quantity=2),
        ]
    )

    result = await cart.validate(TENANT_ID, VENUE_ID, request)

    assert result.total == Decimal("9700.00")
    assert [line.pos_id for line in result.lines] == ["p-1", "p-2"]


@pytest.mark.parametrize(
    ("pos_id", "reason"),
    [("p-stop", "stop_list"), ("p-inactive", "inactive"), ("missing", "not_found")],
)
async def test_unavailable_item_is_rejected(
    cart: CartService,
    pos_id: str,
    reason: str,
) -> None:
    request = CartRequest(lines=[CartLineRequest(pos_id=pos_id, quantity=1)])

    with pytest.raises(CartItemUnavailable) as exc:
        await cart.validate(TENANT_ID, VENUE_ID, request)

    assert exc.value.pos_id == pos_id
    assert exc.value.reason == reason


async def test_currency_mismatch_is_rejected(cart: CartService) -> None:
    request = CartRequest(
        lines=[
            CartLineRequest(pos_id="p-1", quantity=1),
            CartLineRequest(pos_id="p-usd", quantity=1),
        ]
    )

    with pytest.raises(CartCurrencyMismatch):
        await cart.validate(TENANT_ID, VENUE_ID, request)


def test_quantity_and_float_price_are_validated() -> None:
    with pytest.raises(ValidationError):
        CartLineRequest(pos_id="p-1", quantity=0)

    with pytest.raises(ValidationError):
        CartLineRequest(pos_id="p-1", quantity=1, client_unit_price=1.5)


async def test_modifiers_are_rejected_loudly(cart: CartService) -> None:
    """Контракт не врёт: опции заявлены, но в цене не участвуют — значит 409, не тишина."""

    request = CartRequest(lines=[CartLineRequest(pos_id="p-1", quantity=1, modifier_option_ids=["m-1"])])

    with pytest.raises(CartModifiersNotSupported):
        await cart.validate(TENANT_ID, VENUE_ID, request)
