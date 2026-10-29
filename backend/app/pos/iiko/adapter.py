"""iiko-адаптер против mock-pos.

apiLogin кэшируется в памяти процесса; apiLogin/token не логируются и не
попадают в тексты ошибок.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.pos.dto import (
    PosCapabilities,
    PosMenu,
    PosMenuCategory,
    PosMenuItem,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListItem,
    StopListUpdate,
)
from app.pos.port import PosPort

TOKEN_TTL_SECONDS = 1800


class IikoError(Exception):
    pass


class IikoAdapter(PosPort):
    capabilities = PosCapabilities(ordering=True, stop_list=True, modifiers=True, fiscal=False)

    def __init__(
        self,
        base_url: str,
        *,
        api_login: str,
        timeout: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_login = api_login
        self._timeout = timeout
        self._transport = transport
        self._token: str | None = None
        self._token_until = 0.0

    async def pull_menu(self) -> PosMenu:
        payload = await self._request("GET", "/iiko/api/1/nomenclature")
        groups = payload.get("groups", [])
        products = payload.get("products", [])

        return PosMenu(
            categories=tuple(PosMenuCategory(pos_id=str(row["id"]), name=str(row["name"])) for row in groups),
            items=tuple(
                PosMenuItem(
                    pos_id=str(row["id"]),
                    category_pos_id=row.get("groupId"),
                    name=str(row["name"]),
                    description=row.get("description"),
                    price=row["price"],
                    currency=str(row.get("currency", "KZT")),
                    ntin=row.get("ntin"),
                    is_stop_list=bool(row.get("is_stop_list", False)),
                    is_active=bool(row.get("is_active", True)),
                )
                for row in products
            ),
        )

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        payload = await self._request(
            "POST",
            "/iiko/api/1/order/create",
            body={
                "client_order_id": order.client_order_id,
                "table": order.table_label,
                "total": str(order.total),
                "currency": order.currency,
                "items": [
                    {
                        "pos_id": line.pos_id,
                        "quantity": line.quantity,
                        "price": str(line.price),
                    }
                    for line in order.items
                ],
            },
        )
        return PosOrderResult(
            pos_order_id=str(payload["pos_order_id"]),
            status=str(payload["status"]),
        )

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        payload = await self._request("GET", f"/iiko/api/1/order/status/{pos_order_id}")
        return PosOrderStatus(
            pos_order_id=str(payload["pos_order_id"]),
            status=str(payload["status"]),
        )

    async def pull_stop_list(self) -> StopListUpdate:
        payload = await self._request("GET", "/iiko/api/1/stop-lists")
        return StopListUpdate(
            items=tuple(
                StopListItem(
                    pos_id=str(row["pos_id"]),
                    is_stop_list=bool(row.get("is_stop_list", True)),
                    reason=row.get("reason"),
                )
                for row in payload.get("stopList", [])
            )
        )

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        return update

    async def _get_token(self) -> str:
        now = time.monotonic()
        if self._token and now < self._token_until:
            return self._token

        payload = await self._request(
            "POST",
            "/iiko/api/1/auth",
            body={"apiLogin": self._api_login},
            authenticated=False,
        )
        self._token = str(payload["token"])
        self._token_until = now + TOKEN_TTL_SECONDS
        return self._token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        authenticated: bool = True,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if authenticated:
            headers["Authorization"] = f"Bearer {await self._get_token()}"

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.request(method, path, json=body, headers=headers)
                response.raise_for_status()
                data: Any = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise IikoError("iiko недоступен или вернул ошибку") from exc

        if not isinstance(data, dict):
            raise IikoError("iiko вернул некорректный ответ")
        return data
