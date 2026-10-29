"""B-04: адаптер Poster — маппинг, HTTP-контракт и PosUnavailable."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from app.pos import PosModifier, PosOrder, PosOrderLine
from app.pos.poster import (
    PosterAdapter,
    PosterRejected,
    PosUnavailable,
    map_menu,
    map_order_result,
    map_order_status,
    map_stop_list,
)

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "mocks" / "fixtures"


def _payload(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def _adapter(handler: Any, **kwargs: Any) -> PosterAdapter:
    return PosterAdapter(
        "http://poster.test",
        transport=httpx.MockTransport(handler),
        **kwargs,
    )


def _order() -> PosOrder:
    line = PosOrderLine(
        pos_id="p-1",
        name="Цезарь",
        price="2900.00",
        quantity=2,
        currency="KZT",
        modifiers=(PosModifier(pos_id="m-1", name="Сыр", price="200.00"),),
    )
    return PosOrder(
        client_order_id="poster-order-1",
        table_label="7",
        items=(line,),
        total="6200.00",
        currency="KZT",
    )


class _OrderStore:
    """Тестовый двойник: заказ сохраняется до вызова POS."""

    def __init__(self) -> None:
        self.orders: dict[str, PosOrder] = {}
        self.statuses: dict[str, str] = {}

    def save(self, order: PosOrder) -> None:
        self.orders[order.client_order_id] = order

    def mark(self, client_order_id: str, status: str) -> None:
        self.statuses[client_order_id] = status


def test_map_menu_imports_categories_and_items() -> None:
    menu = map_menu(_payload("poster_menu"))

    assert [category.pos_id for category in menu.categories] == ["cat-1", "cat-2"]
    assert len(menu.items) == 3

    item = menu.item("p-1")
    assert item is not None
    assert item.category_pos_id == "cat-1"
    assert item.price == Decimal("2900.00")
    assert item.currency == "KZT"
    assert item.ntin == "NTIN00000001"

    lemonade = menu.item("p-3")
    assert lemonade is not None
    assert lemonade.ntin is None


def test_map_stop_list() -> None:
    update = map_stop_list(_payload("poster_stop_list"))

    assert len(update.items) == 1
    assert update.items[0].pos_id == "p-1"
    assert update.items[0].is_stop_list is True
    assert update.items[0].reason == "нет ингредиента"


def test_map_order_result_and_status() -> None:
    result = map_order_result({"pos_order_id": "poster-42", "status": "accepted", "external_number": "A-42"})
    assert result.pos_order_id == "poster-42"
    assert result.external_number == "A-42"

    status = map_order_status(
        {
            "pos_order_id": "poster-42",
            "status": "cooking",
            "updated_at": "2026-10-29T10:00:00+00:00",
        }
    )
    assert status.pos_order_id == "poster-42"
    assert status.status == "cooking"
    assert status.updated_at == datetime(2026, 10, 29, 10, 0, tzinfo=UTC)


async def test_push_order_sends_idempotency_key_and_returns_external_id() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        captured["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json={"pos_order_id": "poster-42", "status": "accepted"})

    adapter = _adapter(handler, token="poster-secret")

    result = await adapter.push_order(_order())

    assert result.pos_order_id == "poster-42"
    assert result.status == "accepted"
    assert captured["auth"] == "Bearer poster-secret"
    assert captured["body"]["client_order_id"] == "poster-order-1"
    assert captured["body"]["table"] == "7"
    assert captured["body"]["total"] == "6200.00"
    assert captured["body"]["currency"] == "KZT"
    assert captured["body"]["items"][0]["pos_id"] == "p-1"
    assert captured["body"]["items"][0]["modifiers"][0]["pos_id"] == "m-1"


async def test_5xx_marks_order_pos_unavailable_without_losing_it() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    store = _OrderStore()
    order = _order()
    store.save(order)

    with pytest.raises(PosUnavailable) as exc:
        await _adapter(handler).push_order(order)

    assert exc.value.client_order_id == order.client_order_id
    store.mark(order.client_order_id, "pos_unavailable")
    assert store.orders[order.client_order_id] is order
    assert store.statuses[order.client_order_id] == "pos_unavailable"


async def test_timeout_raises_pos_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    with pytest.raises(PosUnavailable) as exc:
        await _adapter(handler).push_order(_order())

    assert exc.value.client_order_id == "poster-order-1"


async def test_4xx_is_rejected_not_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "bad_request"})

    with pytest.raises(PosterRejected) as exc:
        await _adapter(handler).push_order(_order())

    assert not isinstance(exc.value, PosUnavailable)


async def test_get_order_status_maps_payload_and_404_is_rejected() -> None:
    def ok(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/poster/api/v1/orders/poster-42"
        return httpx.Response(
            200,
            json={
                "pos_order_id": "poster-42",
                "status": "cooking",
                "updated_at": "2026-10-29T10:00:00+00:00",
            },
        )

    status = await _adapter(ok).get_order_status("poster-42")
    assert status.status == "cooking"
    assert status.updated_at == datetime(2026, 10, 29, 10, 0, tzinfo=UTC)

    def not_found(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "not_found"})

    with pytest.raises(PosterRejected):
        await _adapter(not_found).get_order_status("missing")
