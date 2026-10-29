"""HTTP-адаптер Poster.

Важно: адаптер не хранит заказы. При ``PosUnavailable`` вызывающий доменный
сервис обязан сохранить заказ и поставить статус ``pos_unavailable``, а затем
поставить его в очередь на повтор. Тест B-04 фиксирует этот контракт: заказ,
сохранённый до вызова, остаётся целым и помечается.

Секреты Poster не логируются и не попадают в DTO/исключения.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.pos.dto import (
    PosCapabilities,
    PosMenu,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListUpdate,
)
from app.pos.port import PosPort
from app.pos.poster.mapping import map_menu, map_order_result, map_order_status


class PosterError(Exception):
    """Базовая ошибка адаптера Poster."""


class PosterRejected(PosterError):
    """POS ответил 4xx или мусором — повторять тот же запрос бессмысленно."""


class PosUnavailable(PosterError):
    """POS недоступен: 5xx, таймаут, транспорт. Заказ нужно пометить и повторить."""

    def __init__(self, message: str, *, client_order_id: str | None = None) -> None:
        super().__init__(message)
        self.client_order_id = client_order_id


class PosterAdapter(PosPort):
    capabilities = PosCapabilities(ordering=True, stop_list=True, modifiers=True, fiscal=False)

    def __init__(
        self,
        base_url: str,
        *,
        token: str | None = None,
        timeout: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout
        self._transport = transport

    async def pull_menu(self) -> PosMenu:
        payload = await self._request("GET", "/poster/api/v1/menu")
        return map_menu(payload)

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        payload = {
            "client_order_id": order.client_order_id,
            "table": order.table_label,
            "total": str(order.total),
            "currency": order.currency,
            "items": [
                {
                    "pos_id": line.pos_id,
                    "name": line.name,
                    "price": str(line.price),
                    "quantity": line.quantity,
                    "currency": line.currency,
                    "modifiers": [
                        {
                            "pos_id": modifier.pos_id,
                            "name": modifier.name,
                            "price": str(modifier.price),
                        }
                        for modifier in line.modifiers
                    ],
                }
                for line in order.items
            ],
        }
        result = await self._request(
            "POST",
            "/poster/api/v1/orders",
            payload,
            client_order_id=order.client_order_id,
        )
        return map_order_result(result)

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        payload = await self._request("GET", f"/poster/api/v1/orders/{pos_order_id}")
        return map_order_status(payload)

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        # Poster присылает событие уже разобранным в StopListUpdate; адаптер
        # подтверждает нормализованный вид. Pull стоп-листа — отдельный сценарий.
        return update

    async def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        client_order_id: str | None = None,
    ) -> Any:
        headers: dict[str, str] = {}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.request(method, path, json=payload, headers=headers)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise PosUnavailable("Poster недоступен", client_order_id=client_order_id) from exc

        if response.status_code >= 500:
            raise PosUnavailable(
                f"Poster вернул {response.status_code}",
                client_order_id=client_order_id,
            )
        if response.status_code >= 400:
            raise PosterRejected(f"Poster отклонил запрос: {response.status_code}")

        try:
            return response.json()
        except ValueError as exc:
            raise PosterRejected("Poster вернул не-JSON") from exc
