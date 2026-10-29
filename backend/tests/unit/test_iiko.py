"""B-06: iiko-адаптер, токен-кеш и маппинг."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from app.pos import PosMenu, PosOrder, PosOrderLine, StopListItem, StopListUpdate
from app.pos.iiko import IikoAdapter, IikoError

LOGIN = "secret-api-login"


def _order() -> PosOrder:
    return PosOrder(
        client_order_id="iiko-order-1",
        items=(
            PosOrderLine(
                pos_id="iiko-p-1",
                name="Цезарь",
                price="2900.00",
                quantity=1,
                currency="KZT",
            ),
        ),
        total="2900.00",
        currency="KZT",
    )


def _handler(calls: dict[str, int]) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls[path] = calls.get(path, 0) + 1

        if path.endswith("/auth"):
            return httpx.Response(200, json={"token": "iiko-token"})
        if path.endswith("/nomenclature"):
            return httpx.Response(
                200,
                json={
                    "groups": [{"id": "g-1", "name": "Салаты"}],
                    "products": [
                        {
                            "id": "iiko-p-1",
                            "groupId": "g-1",
                            "name": "Цезарь",
                            "price": "2900.00",
                            "currency": "KZT",
                        }
                    ],
                },
            )
        if path.endswith("/stop-lists"):
            return httpx.Response(
                200,
                json={"stopList": [{"pos_id": "iiko-p-1", "is_stop_list": True}]},
            )
        if path.endswith("/order/create"):
            return httpx.Response(200, json={"pos_order_id": "iiko-1", "status": "accepted"})
        if "/order/status/" in path:
            return httpx.Response(
                200,
                json={"pos_order_id": path.rsplit("/", 1)[-1], "status": "cooking"},
            )
        return httpx.Response(404)

    return handler


def _adapter(handler: Any) -> IikoAdapter:
    return IikoAdapter(
        "https://iiko.test",
        api_login=LOGIN,
        transport=httpx.MockTransport(handler),
    )


async def test_api_login_is_cached_and_menu_maps() -> None:
    calls: dict[str, int] = {}
    adapter = _adapter(_handler(calls))

    first = await adapter.pull_menu()
    second = await adapter.pull_menu()

    assert isinstance(first, PosMenu)
    assert [item.pos_id for item in first.items] == ["iiko-p-1"]
    assert first.items[0].category_pos_id == "g-1"
    assert second.items[0].price == 2900
    assert calls["/iiko/api/1/auth"] == 1


async def test_stop_list_and_order_status() -> None:
    calls: dict[str, int] = {}
    adapter = _adapter(_handler(calls))

    stop_list = await adapter.pull_stop_list()
    assert stop_list.items[0].pos_id == "iiko-p-1"

    result = await adapter.push_order(_order())
    assert result.pos_order_id == "iiko-1"

    status = await adapter.get_order_status("iiko-1")
    assert status.status == "cooking"


async def test_on_stop_list_echoes_normalized_update() -> None:
    adapter = _adapter(_handler({}))
    update = StopListUpdate(items=(StopListItem(pos_id="iiko-p-1"),))
    assert await adapter.on_stop_list(update) == update


async def test_error_does_not_leak_login_or_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    adapter = _adapter(handler)
    with pytest.raises(IikoError) as exc:
        await adapter.pull_menu()

    assert LOGIN not in str(exc.value)
    assert "iiko-token" not in str(exc.value)
