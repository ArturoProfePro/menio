"""Сценарий заказа: идемпотентность, сохранение, отправка в POS.

Порядок важен:
1. валидация корзины и вставка заказа/позиций — одна транзакция;
2. коммит;
3. вызов POS уже после коммита (через `PosDelivery`);
4. успех — статус из POS, ошибка — `pos_unavailable` + очередь.

Сервис не содержит SQL и не знает, какой POS подключён: за первое отвечает
`OrderRepository`, за второе — `PosResolver`.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.errors import OrderNotFound, VenueNotFound
from app.core.tenancy.context import tenant_transaction
from app.ordering.cart import CartService
from app.ordering.delivery import PosDelivery
from app.ordering.events import OrderEventBus
from app.ordering.queue import PosRetryQueue
from app.ordering.repository import OrderRepository
from app.ordering.schemas import CreateOrderRequest, OrderLineView, OrderView
from app.pos.port import PosPort
from app.pos.resolver import PosResolver, StaticPosResolver

KITCHEN_STATUSES = frozenset({"accepted", "cancelled", "ready", "completed"})

__all__ = ["KITCHEN_STATUSES", "OrderNotFound", "OrderService", "VenueNotFound"]


def _as_resolver(pos: PosPort | PosResolver | None) -> PosResolver:
    """Принимает порт, резолвер или None: адаптер оборачивается в статический резолвер."""

    if pos is None:
        return StaticPosResolver(None)
    if hasattr(pos, "for_venue"):
        return pos  # type: ignore[return-value]
    return StaticPosResolver(pos)


class OrderService:
    def __init__(
        self,
        engine: AsyncEngine,
        cart: CartService,
        pos: PosPort | PosResolver | None,
        queue: PosRetryQueue,
        events: OrderEventBus | None = None,
    ) -> None:
        self._engine = engine
        self._cart = cart
        self._repo = OrderRepository()
        self._delivery = PosDelivery(engine, self._repo, queue, _as_resolver(pos), events)

    async def create(self, tenant_id: uuid.UUID, request: CreateOrderRequest) -> OrderView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            if not await self._repo.venue_exists(conn, request.venue_id):
                raise VenueNotFound(str(request.venue_id))

            cart = await self._cart.validate_in_connection(conn, request.venue_id, request.cart)
            order_id, created = await self._repo.insert_order(conn, tenant_id, request, cart)
            if created:
                await self._repo.insert_lines(conn, tenant_id, order_id, cart.lines)

        if created:
            await self._delivery.emit(
                tenant_id,
                "order.created",
                order_id,
                "created",
                {"client_order_id": request.client_order_id},
            )
            await self._delivery.submit(tenant_id, request.venue_id, order_id, request, cart)

        return await self.get(tenant_id, order_id)

    async def set_status(
        self,
        tenant_id: uuid.UUID,
        order_id: uuid.UUID,
        status: str,
    ) -> None:
        """Действие кухни: принять/отклонить заказ."""
        if status not in KITCHEN_STATUSES:
            raise ValueError(f"недопустимый статус кухни: {status}")
        await self._delivery.mark(tenant_id, order_id, status)

    async def get(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> OrderView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            order = await self._repo.get(conn, order_id)
            if order is None:
                raise OrderNotFound(str(order_id))
            lines = await self._repo.lines(conn, order_id)

        return self._to_view(order, lines)

    async def drain(self, limit: int = 10) -> int:
        """Обработать очередь повтора. Возвращает число успешно отправленных."""
        return await self._delivery.drain(limit)

    @staticmethod
    def _to_view(order: Any, lines: Sequence[Any]) -> OrderView:
        order_lines = [
            OrderLineView(
                menu_item_id=line["menu_item_id"],
                pos_id=str(line["pos_id"] or ""),
                name=str(line["name"]),
                quantity=int(line["quantity"]),
                unit_price=Decimal(line["price"]),
                line_total=Decimal(line["price"]) * int(line["quantity"]),
                currency=str(order["currency"]),
            )
            for line in lines
        ]
        return OrderView(
            id=order["id"],
            client_order_id=str(order["client_order_id"]),
            status=str(order["status"]),
            total=Decimal(order["total"]),
            currency=str(order["currency"]),
            pos_order_id=order["pos_order_id"],
            table_label=order["table_label"],
            customer_name=order["customer_name"],
            created_at=order["created_at"],
            lines=order_lines,
        )
