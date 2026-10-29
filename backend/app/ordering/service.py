"""Создание заказа: идемпотентность, сохранение, POS и очередь повтора.

Порядок важен:
1. валидация корзины и вставка заказа/позиций — одна транзакция;
2. коммит;
3. вызов POS уже после коммита;
4. успех — статус accepted + внешний id, ошибка — pos_unavailable + очередь.

Поэтому падение POS (или процесса после коммита) не теряет заказ. Дубликат
client_order_id возвращает существующий заказ и не отправляет его в POS второй раз.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.tenancy.context import tenant_transaction
from app.ordering.cart import CartService, ValidatedCart
from app.ordering.events import OrderEventBus
from app.ordering.queue import PosRetryQueue
from app.ordering.schemas import CreateOrderRequest, OrderLineView, OrderView
from app.pos.dto import PosOrder, PosOrderLine
from app.pos.port import PosPort
from app.pos.poster import PosUnavailable


class OrderNotFound(Exception):
    pass


class VenueNotFound(Exception):
    pass


class OrderService:
    def __init__(
        self,
        engine: AsyncEngine,
        cart: CartService,
        pos: PosPort | None,
        queue: PosRetryQueue,
        events: OrderEventBus | None = None,
    ) -> None:
        self._engine = engine
        self._cart = cart
        self._pos = pos
        self._queue = queue
        self._events = events

    async def create(self, tenant_id: uuid.UUID, request: CreateOrderRequest) -> OrderView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            if not await self._venue_exists(conn, request.venue_id):
                raise VenueNotFound(str(request.venue_id))

            cart = await self._cart.validate_in_connection(conn, request.venue_id, request.cart)
            order_id, created = await self._insert_order(conn, tenant_id, request, cart)
            if created:
                await self._insert_lines(conn, tenant_id, order_id, cart)

        if created:
            await self._emit(
                tenant_id,
                "order.created",
                order_id,
                "created",
                {"client_order_id": request.client_order_id},
            )
            await self._push_to_pos(tenant_id, order_id, cart, request)

        return await self.get(tenant_id, order_id)

    async def set_status(
        self,
        tenant_id: uuid.UUID,
        order_id: uuid.UUID,
        status: str,
    ) -> None:
        """Действие кухни: принять/отклонить заказ."""
        if status not in {"accepted", "cancelled", "ready", "completed"}:
            raise ValueError(f"недопустимый статус кухни: {status}")
        await self._set_status(tenant_id, order_id, status)

    async def get(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> OrderView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            order = (
                (
                    await conn.execute(
                        text(
                            """
                            select id, client_order_id, status, total, currency,
                                   pos_order_id, table_label, created_at
                            from orders
                            where id = :order_id
                            """
                        ),
                        {"order_id": order_id},
                    )
                )
                .mappings()
                .first()
            )
            if order is None:
                raise OrderNotFound(str(order_id))

            lines = (
                (
                    await conn.execute(
                        text(
                            """
                            select oi.menu_item_id, oi.name, oi.quantity, oi.price,
                                   mi.pos_id
                            from order_item oi
                            left join menu_item mi on mi.id = oi.menu_item_id
                            where oi.order_id = :order_id
                            order by oi.name
                            """
                        ),
                        {"order_id": order_id},
                    )
                )
                .mappings()
                .all()
            )

        return self._to_view(order, lines)

    async def drain(self, limit: int = 10) -> int:
        """Обработать очередь повтора. Возвращает число успешно отправленных."""
        processed = 0
        for _ in range(limit):
            item = await self._queue.pop()
            if item is None:
                break
            tenant_id, order_id = item
            try:
                ok = await self._retry_order(tenant_id, order_id)
            except Exception:
                ok = False
            if not ok:
                # Не теряем заказ; следующая попытка — позже.
                await self._queue.enqueue(tenant_id, order_id)
                break
            processed += 1
        return processed

    async def _retry_order(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> bool:
        if self._pos is None:
            return False

        async with tenant_transaction(self._engine, tenant_id) as conn:
            order = (
                (
                    await conn.execute(
                        text(
                            """
                            select id, client_order_id, status, total, currency, table_label
                            from orders
                            where id = :order_id
                            """
                        ),
                        {"order_id": order_id},
                    )
                )
                .mappings()
                .first()
            )
            if order is None:
                return True
            if order["status"] != "pos_unavailable":
                return True

            rows = (
                (
                    await conn.execute(
                        text(
                            """
                            select oi.name, oi.quantity, oi.price, mi.pos_id
                            from order_item oi
                            left join menu_item mi on mi.id = oi.menu_item_id
                            where oi.order_id = :order_id
                            order by oi.name
                            """
                        ),
                        {"order_id": order_id},
                    )
                )
                .mappings()
                .all()
            )

        if not rows:
            return False

        pos_order = PosOrder(
            client_order_id=str(order["client_order_id"]),
            table_label=order["table_label"],
            items=tuple(
                PosOrderLine(
                    pos_id=str(row["pos_id"]),
                    name=str(row["name"]),
                    price=row["price"],
                    quantity=int(row["quantity"]),
                    currency=str(order["currency"]),
                )
                for row in rows
            ),
            total=order["total"],
            currency=str(order["currency"]),
        )

        try:
            result = await self._pos.push_order(pos_order)
        except Exception:
            return False

        await self._set_status(tenant_id, order_id, result.status, result.pos_order_id)
        return True

    async def _venue_exists(self, conn: AsyncConnection, venue_id: uuid.UUID) -> bool:
        return bool(
            (
                await conn.execute(
                    text("select exists(select 1 from venue where id = :venue_id)"),
                    {"venue_id": venue_id},
                )
            ).scalar_one()
        )

    async def _insert_order(
        self,
        conn: AsyncConnection,
        tenant_id: uuid.UUID,
        request: CreateOrderRequest,
        cart: ValidatedCart,
    ) -> tuple[uuid.UUID, bool]:
        inserted = (
            await conn.execute(
                text(
                    """
                        insert into orders
                          (tenant_id, venue_id, client_order_id, status, total,
                           currency, table_label)
                        values
                          (:tenant_id, :venue_id, :client_order_id, 'created', :total,
                           :currency, :table_label)
                        on conflict (tenant_id, client_order_id) do nothing
                        returning id
                        """
                ),
                {
                    "tenant_id": tenant_id,
                    "venue_id": request.venue_id,
                    "client_order_id": request.client_order_id,
                    "total": cart.total,
                    "currency": cart.currency,
                    "table_label": request.table_label,
                },
            )
        ).first()
        if inserted is not None:
            return inserted[0], True

        existing = (
            await conn.execute(
                text(
                    """
                    select id from orders
                    where client_order_id = :client_order_id
                    """
                ),
                {"client_order_id": request.client_order_id},
            )
        ).scalar_one()
        return existing, False

    async def _insert_lines(
        self,
        conn: AsyncConnection,
        tenant_id: uuid.UUID,
        order_id: uuid.UUID,
        cart: ValidatedCart,
    ) -> None:
        for line in cart.lines:
            await conn.execute(
                text(
                    """
                    insert into order_item
                      (tenant_id, order_id, menu_item_id, name, price, quantity, modifiers)
                    values
                      (:tenant_id, :order_id, :menu_item_id, :name, :price, :quantity,
                       cast(:modifiers as jsonb))
                    """
                ),
                {
                    "tenant_id": tenant_id,
                    "order_id": order_id,
                    "menu_item_id": line.menu_item_id,
                    "name": line.name,
                    "price": line.unit_price,
                    "quantity": line.quantity,
                    "modifiers": json.dumps([], ensure_ascii=False),
                },
            )

    async def _push_to_pos(
        self,
        tenant_id: uuid.UUID,
        order_id: uuid.UUID,
        cart: ValidatedCart,
        request: CreateOrderRequest,
    ) -> None:
        if self._pos is None:
            await self._queue_for_retry(tenant_id, order_id)
            return

        pos_order = PosOrder(
            client_order_id=request.client_order_id,
            table_label=request.table_label,
            items=tuple(
                PosOrderLine(
                    pos_id=line.pos_id,
                    name=line.name,
                    price=line.unit_price,
                    quantity=line.quantity,
                    currency=line.currency,
                )
                for line in cart.lines
            ),
            total=cart.total,
            currency=cart.currency,
        )

        try:
            result = await self._pos.push_order(pos_order)
        except PosUnavailable:
            await self._queue_for_retry(tenant_id, order_id)
        except Exception:
            await self._set_status(tenant_id, order_id, "pos_error")
        else:
            await self._set_status(tenant_id, order_id, result.status, result.pos_order_id)

    async def _queue_for_retry(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> None:
        await self._set_status(tenant_id, order_id, "pos_unavailable")
        await self._queue.enqueue(tenant_id, order_id)

    async def _set_status(
        self,
        tenant_id: uuid.UUID,
        order_id: uuid.UUID,
        status: str,
        pos_order_id: str | None = None,
    ) -> None:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            await conn.execute(
                text(
                    """
                    update orders
                    set status = :status,
                        pos_order_id = coalesce(:pos_order_id, pos_order_id),
                        updated_at = now()
                    where id = :order_id
                    """
                ),
                {"status": status, "pos_order_id": pos_order_id, "order_id": order_id},
            )
        await self._emit(
            tenant_id,
            "order.status",
            order_id,
            status,
            {"pos_order_id": pos_order_id},
        )

    async def _emit(
        self,
        tenant_id: uuid.UUID,
        event_type: str,
        order_id: uuid.UUID,
        status: str,
        payload: dict[str, object] | None = None,
    ) -> None:
        if self._events is not None:
            await self._events.publish(tenant_id, event_type, order_id, status, payload)

    @staticmethod
    def _to_view(
        order: Any,
        lines: Sequence[Any],
    ) -> OrderView:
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
            created_at=order["created_at"],
            lines=order_lines,
        )
