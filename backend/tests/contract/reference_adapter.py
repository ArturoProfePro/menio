"""Эталонный адаптер для контрактного suite.

Это не продакшен-адаптер и не замена B-04: он показывает, что контракт
действительно исполним против mock-pos. Любой реальный адаптер обязан
проходить тот же набор тестов.
"""

from __future__ import annotations

from typing import Any

import httpx
from app.pos import (
    PosCapabilities,
    PosMenu,
    PosMenuCategory,
    PosMenuItem,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListUpdate,
)


class ReferenceAdapter:
    capabilities = PosCapabilities(ordering=True, stop_list=True, modifiers=True, fiscal=False)

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url

    async def pull_menu(self) -> PosMenu:
        payload = await self._request("GET", "/poster/api/v1/menu")
        categories = tuple(
            PosMenuCategory(
                pos_id=row["pos_id"],
                name=row["name"],
                sort_order=row.get("sort_order", 0),
                is_active=row.get("is_active", True),
            )
            for row in payload.get("categories", [])
        )
        items = tuple(
            PosMenuItem(
                pos_id=row["pos_id"],
                category_pos_id=row.get("category_pos_id"),
                name=row["name"],
                description=row.get("description"),
                price=row["price"],
                currency=row["currency"],
                ntin=row.get("ntin"),
                photo_key=row.get("photo_key"),
                is_stop_list=row.get("is_stop_list", False),
                is_active=row.get("is_active", True),
            )
            for row in payload.get("items", [])
        )
        return PosMenu(categories=categories, items=items)

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        payload = {
            "client_order_id": order.client_order_id,
            "table": order.table_label,
            "items": [
                {
                    "pos_id": line.pos_id,
                    "quantity": line.quantity,
                    "price": str(line.price),
                }
                for line in order.items
            ],
        }
        result = await self._request("POST", "/poster/api/v1/orders", payload)
        return PosOrderResult(
            pos_order_id=result["pos_order_id"],
            status=result["status"],
        )

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        result = await self._request("GET", f"/poster/api/v1/orders/{pos_order_id}")
        return PosOrderStatus(pos_order_id=result["pos_order_id"], status=result["status"])

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        return update

    async def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        async with httpx.AsyncClient(base_url=self._base_url, timeout=2.0) as client:
            response = await client.request(method, path, json=payload)
            response.raise_for_status()
            return response.json()
