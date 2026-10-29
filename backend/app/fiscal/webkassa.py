"""Webkassa sandbox-адаптер. Токен — только из секретов."""

from __future__ import annotations

from typing import Any

import httpx

from app.fiscal.service import Receipt, ReceiptRequest


class WebkassaError(Exception):
    pass


class WebkassaAdapter:
    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        timeout: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout
        self._transport = transport

    async def create_receipt(self, request: ReceiptRequest) -> Receipt:
        payload = {
            "order_id": str(request.order_id),
            "amount": str(request.amount),
            "currency": request.currency,
            "idempotency_key": request.idempotency_key,
            "positions": [
                {
                    "name": line.name,
                    "price": str(line.price),
                    "quantity": line.quantity,
                    "service": line.is_service,
                    "ntin": line.ntin,
                }
                for line in request.lines
            ],
        }

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    "/receipts",
                    json=payload,
                    headers={"Authorization": f"Bearer {self._token}"},
                )
                response.raise_for_status()
                data: Any = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise WebkassaError("Webkassa недоступна или вернула ошибку") from exc

        if not isinstance(data, dict):
            raise WebkassaError("Webkassa вернула некорректный ответ")

        return Receipt(
            receipt_id=str(data["id"]),
            url=data.get("url"),
            status=str(data.get("status", "created")),
        )
