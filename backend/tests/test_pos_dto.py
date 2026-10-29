"""B-01: DTO POS-порта и capability flags."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.pos import (
    PosCapabilities,
    PosMenu,
    PosMenuItem,
    PosModifier,
    PosOrder,
    PosOrderLine,
    PosOrderResult,
    PosOrderStatus,
    PosPort,
    StopListItem,
    StopListUpdate,
)
from pydantic import ValidationError


def _item(**overrides: object) -> PosMenuItem:
    data: dict[str, object] = {
        "pos_id": "p1",
        "name": "Плов",
        "price": "1200.00",
        "currency": "KZT",
    }
    data.update(overrides)
    return PosMenuItem.model_validate(data)


def test_menu_item_maps_string_price_and_normalizes_currency() -> None:
    item = _item(currency="kzt", price="1200.50")

    assert item.price == Decimal("1200.50")
    assert item.currency == "KZT"


def test_money_must_not_be_float() -> None:
    with pytest.raises(ValidationError):
        _item(price=1200.5)


def test_negative_price_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _item(price="-1")


def test_menu_lookup_and_duplicate_guard() -> None:
    item = _item()
    menu = PosMenu(items=(item,), categories=())

    assert menu.item("p1") == item
    assert menu.item("missing") is None
    assert not menu.is_empty

    with pytest.raises(ValidationError):
        PosMenu(items=(item, item))


def test_order_line_with_modifiers_counts_total() -> None:
    modifier = PosModifier(pos_id="m1", name="Сыр", price="200")
    line = PosOrderLine(
        pos_id="p1",
        name="Плов",
        price="1000",
        quantity=2,
        currency="KZT",
        modifiers=(modifier,),
    )

    assert line.unit_price == Decimal("1200")
    assert line.line_total == Decimal("2400")


def test_order_total_must_match_lines() -> None:
    line = PosOrderLine(
        pos_id="p1",
        name="Плов",
        price="1000",
        quantity=2,
        currency="KZT",
    )

    order = PosOrder(client_order_id="c1", items=(line,), total="2000", currency="KZT")
    assert order.total == Decimal("2000")

    with pytest.raises(ValidationError):
        PosOrder(client_order_id="c1", items=(line,), total="1999", currency="KZT")


def test_order_rejects_currency_mismatch_and_empty_items() -> None:
    usd_line = PosOrderLine(
        pos_id="p1",
        name="Плов",
        price="10",
        quantity=1,
        currency="USD",
    )

    with pytest.raises(ValidationError):
        PosOrder(client_order_id="c1", items=(usd_line,), total="10", currency="KZT")

    with pytest.raises(ValidationError):
        PosOrder(client_order_id="c1", items=(), total="0", currency="KZT")


def test_order_line_quantity_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        PosOrderLine(pos_id="p1", name="Плов", price="1000", quantity=0, currency="KZT")


def test_stop_list_rejects_duplicates() -> None:
    update = StopListUpdate(items=(StopListItem(pos_id="p1"),))
    assert update.items[0].is_stop_list is True

    with pytest.raises(ValidationError):
        StopListUpdate(
            items=(StopListItem(pos_id="p1"), StopListItem(pos_id="p1")),
        )


class _FakePos:
    capabilities = PosCapabilities(ordering=True, stop_list=True, modifiers=True, fiscal=False)

    async def pull_menu(self) -> PosMenu:
        return PosMenu(items=(_item(),))

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        return PosOrderResult(pos_order_id="pos-1", status="accepted")

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        return PosOrderStatus(pos_order_id=pos_order_id, status="cooking")

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        return update


class _IncompletePos:
    capabilities = PosCapabilities()

    async def pull_menu(self) -> PosMenu:
        return PosMenu()


def test_adapter_satisfies_port_and_exposes_flags() -> None:
    adapter = _FakePos()

    assert isinstance(adapter, PosPort)
    assert adapter.capabilities.ordering is True
    assert adapter.capabilities.stop_list is True
    assert adapter.capabilities.modifiers is True
    assert adapter.capabilities.fiscal is False

    assert not isinstance(_IncompletePos(), PosPort)
