"""Доставка заказа в POS: отправка, повтор, статусы, события.

Отдельный модуль, потому что это единственная часть заказа, которая зависит от
внешнего мира. Сценарий (`OrderService`) решает «что произошло», доставка —
«как об этом узнать POS» и «что делать, если он молчит».
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.tenancy.context import tenant_transaction
from app.ordering.cart import ValidatedCart
from app.ordering.events import OrderEventBus
from app.ordering.queue import PosRetryQueue
from app.ordering.repository import OrderRepository
from app.ordering.schemas import CreateOrderRequest
from app.pos.dto import PosOrder, PosOrderLine
from app.pos.errors import PosError, PosUnavailable
from app.pos.resolver import PosResolver

log = logging.getLogger("menio.order.delivery")


class PosDelivery:
    def __init__(
        self,
        engine: AsyncEngine,
        repository: OrderRepository,
        queue: PosRetryQueue,
        pos: PosResolver,
        events: OrderEventBus | None = None,
    ) -> None:
        self._engine = engine
        self._repo = repository
        self._queue = queue
        self._pos = pos
        self._events = events

    async def emit(
        self,
        tenant_id: uuid.UUID,
        event_type: str,
        order_id: uuid.UUID,
        status: str,
        payload: dict[str, object] | None = None,
    ) -> None:
        if self._events is not None:
            await self._events.publish(tenant_id, event_type, order_id, status, payload)

    async def mark(
        self,
        tenant_id: uuid.UUID,
        order_id: uuid.UUID,
        status: str,
        pos_order_id: str | None = None,
    ) -> None:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            await self._repo.set_status(conn, order_id, status, pos_order_id)
        await self.emit(tenant_id, "order.status", order_id, status, {"pos_order_id": pos_order_id})

    async def queue_for_retry(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> None:
        await self.mark(tenant_id, order_id, "pos_unavailable")
        await self._queue.enqueue(tenant_id, order_id)

    async def submit(
        self,
        tenant_id: uuid.UUID,
        venue_id: uuid.UUID,
        order_id: uuid.UUID,
        request: CreateOrderRequest,
        cart: ValidatedCart,
    ) -> None:
        """Отправляет заказ в POS точки. Заказ уже закоммичен — потерять нельзя."""

        adapter = await self._pos.for_venue(tenant_id, venue_id)
        if adapter is None:
            await self.queue_for_retry(tenant_id, order_id)
            return

        pos_order = PosOrder(
            client_order_id=request.client_order_id,
            table_label=request.table_label,
            customer_name=request.customer_name,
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
            result = await adapter.push_order(pos_order)
        except PosUnavailable:
            await self.queue_for_retry(tenant_id, order_id)
        except PosError as exc:
            log.warning(
                "pos rejected order",
                extra={"order_id": str(order_id), "error": type(exc).__name__},
            )
            await self.mark(tenant_id, order_id, "pos_error")
        except Exception as exc:  # адаптер сломался не по нашему контракту
            log.exception(
                "pos adapter crashed",
                extra={"order_id": str(order_id), "error": type(exc).__name__},
            )
            await self.mark(tenant_id, order_id, "pos_error")
        else:
            await self.mark(tenant_id, order_id, result.status, result.pos_order_id)

    async def drain(self, limit: int = 10) -> int:
        """Повторная отправка очереди. Возвращает число успешно отправленных."""

        processed = 0
        for _ in range(limit):
            item = await self._queue.pop()
            if item is None:
                break
            tenant_id, order_id = item
            try:
                ok = await self._retry(tenant_id, order_id)
            except Exception as exc:
                log.warning(
                    "pos retry failed",
                    extra={"order_id": str(order_id), "error": type(exc).__name__},
                )
                ok = False
            if not ok:
                # Не теряем заказ; следующая попытка — позже.
                await self._queue.enqueue(tenant_id, order_id)
                break
            processed += 1
        return processed

    async def _retry(self, tenant_id: uuid.UUID, order_id: uuid.UUID) -> bool:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            order = await self._repo.get_for_retry(conn, order_id)
            if order is None or order["status"] != "pos_unavailable":
                return True
            rows = await self._repo.retry_lines(conn, order_id)

        if not rows:
            return False

        adapter = await self._pos.for_venue(tenant_id, order["venue_id"])
        if adapter is None:
            return False

        pos_order = PosOrder(
            client_order_id=str(order["client_order_id"]),
            table_label=order["table_label"],
            customer_name=order["customer_name"],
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
            result = await adapter.push_order(pos_order)
        except Exception as exc:
            log.warning(
                "pos retry push failed",
                extra={"order_id": str(order_id), "error": type(exc).__name__},
            )
            return False

        await self.mark(tenant_id, order_id, result.status, result.pos_order_id)
        return True
