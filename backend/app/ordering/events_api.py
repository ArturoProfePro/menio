"""SSE-эндпоинт кухни.

Клиент EventSource сам переподключается и присылает Last-Event-ID; шина
отдаёт пропущенные события из буфера, поэтому после разрыва состояние
восстанавливается без ручного refresh.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.ordering.api import get_order_service
from app.ordering.events import OrderEvent, OrderEventBus
from app.ordering.service import OrderService
from app.tenancy.dependencies import require_staff
from app.tenancy.tokens import StaffPrincipal

router = APIRouter(prefix="/api/v1/kitchen", tags=["kitchen"])
HEARTBEAT_SECONDS = 15.0


def get_event_bus(request: Request) -> OrderEventBus:
    bus = getattr(request.app.state, "order_event_bus", None)
    if isinstance(bus, OrderEventBus):
        return bus
    bus = OrderEventBus()
    request.app.state.order_event_bus = bus
    return bus


async def _event_stream(
    bus: OrderEventBus,
    tenant_id: uuid.UUID,
    last_event_id: int,
) -> AsyncIterator[str]:
    iterator = bus.subscribe(tenant_id, last_event_id)
    try:
        while True:
            try:
                event: OrderEvent = await asyncio.wait_for(anext(iterator), timeout=HEARTBEAT_SECONDS)
            except TimeoutError:
                yield ": ping\n\n"
                continue
            yield f"id: {event.seq}\ndata: {event.model_dump_json()}\n\n"
    finally:
        await iterator.aclose()


@router.get("/events")
async def kitchen_events(
    request: Request,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    try:
        after = int(last_event_id or "0")
    except ValueError:
        after = 0

    bus = get_event_bus(request)
    return StreamingResponse(
        _event_stream(bus, principal.tenant_id, after),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class KitchenStatusRequest(BaseModel):
    status: str = Field(pattern=r"^(accepted|cancelled|ready|completed)$")


@router.patch("/orders/{order_id}", status_code=204)
async def set_kitchen_status(
    order_id: uuid.UUID,
    payload: KitchenStatusRequest,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> None:
    await service.set_status(principal.tenant_id, order_id, payload.status)
