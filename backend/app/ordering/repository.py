"""SQL заказов. Только чтение и запись: никаких правил и никакого HTTP.

Репозиторий принимает уже открытое соединение с контекстом тенанта — транзакцию
открывает сценарий (use case), чтобы валидация корзины и вставка заказа были
в одной транзакции и без TOCTOU-окна.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.ordering.cart import CartLineResult, ValidatedCart
from app.ordering.schemas import CreateOrderRequest


class OrderRepository:
    async def venue_exists(self, conn: AsyncConnection, venue_id: uuid.UUID) -> bool:
        result = await conn.execute(
            text("select exists(select 1 from venue where id = :venue_id)"),
            {"venue_id": venue_id},
        )
        return bool(result.scalar_one())

    async def insert_order(
        self,
        conn: AsyncConnection,
        tenant_id: uuid.UUID,
        request: CreateOrderRequest,
        cart: ValidatedCart,
    ) -> tuple[uuid.UUID, bool]:
        """Возвращает (order_id, создан_ли). Дубликат client_order_id — не ошибка."""

        inserted = (
            await conn.execute(
                text(
                    """
                    insert into orders
                      (tenant_id, venue_id, client_order_id, status, total,
                       currency, table_label, customer_name)
                    values
                      (:tenant_id, :venue_id, :client_order_id, 'created', :total,
                       :currency, :table_label, :customer_name)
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
                    "customer_name": request.customer_name,
                },
            )
        ).first()
        if inserted is not None:
            return inserted[0], True

        existing = (
            await conn.execute(
                text("select id from orders where client_order_id = :client_order_id"),
                {"client_order_id": request.client_order_id},
            )
        ).scalar_one()
        return existing, False

    async def insert_lines(
        self,
        conn: AsyncConnection,
        tenant_id: uuid.UUID,
        order_id: uuid.UUID,
        lines: Sequence[CartLineResult],
    ) -> None:
        for line in lines:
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

    async def get(self, conn: AsyncConnection, order_id: uuid.UUID) -> Any | None:
        return (
            (
                await conn.execute(
                    text(
                        """
                        select id, client_order_id, status, total, currency,
                               pos_order_id, table_label, customer_name, created_at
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

    async def lines(self, conn: AsyncConnection, order_id: uuid.UUID) -> Sequence[Any]:
        return (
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

    async def get_for_retry(self, conn: AsyncConnection, order_id: uuid.UUID) -> Any | None:
        return (
            (
                await conn.execute(
                    text(
                        """
                        select id, client_order_id, status, total, currency,
                               table_label, customer_name, venue_id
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

    async def retry_lines(self, conn: AsyncConnection, order_id: uuid.UUID) -> Sequence[Any]:
        return (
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

    async def set_status(
        self,
        conn: AsyncConnection,
        order_id: uuid.UUID,
        status: str,
        pos_order_id: str | None = None,
    ) -> None:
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
