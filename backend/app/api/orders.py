"""HTTP-роуты заказа (staff). Гость ходит через /api/v1/public/orders."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.tenancy.context import TenantContext
from app.core.tenancy.dependencies import require_tenant_context
from app.ordering.cart import CartModifiersNotSupported, CartService, CartValidationError
from app.ordering.queue import InMemoryPosRetryQueue, RedisPosRetryQueue
from app.ordering.schemas import CreateOrderRequest, OrderView
from app.ordering.service import OrderNotFound, OrderService, VenueNotFound

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


def get_order_service(request: Request) -> OrderService:
    injected = getattr(request.app.state, "order_service", None)
    if isinstance(injected, OrderService):
        return injected

    queue = getattr(request.app.state, "pos_retry_queue", None)
    if queue is None:
        redis = getattr(request.app.state, "redis", None)
        queue = RedisPosRetryQueue(redis) if redis is not None else InMemoryPosRetryQueue()
        request.app.state.pos_retry_queue = queue

    service = OrderService(
        engine=request.app.state.engine,
        cart=CartService(request.app.state.engine),
        pos=getattr(request.app.state, "pos_resolver", None) or getattr(request.app.state, "pos", None),
        queue=queue,
        events=getattr(request.app.state, "order_event_bus", None),
    )
    request.app.state.order_service = service
    return service


@router.post("", response_model=OrderView, status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: CreateOrderRequest,
    tenant: Annotated[TenantContext, Depends(require_tenant_context)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderView:
    try:
        return await service.create(tenant.tenant_id, payload)
    except VenueNotFound as exc:
        raise HTTPException(status_code=404, detail="venue not found") from exc
    except CartModifiersNotSupported as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except CartValidationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{order_id}", response_model=OrderView)
async def get_order(
    order_id: uuid.UUID,
    tenant: Annotated[TenantContext, Depends(require_tenant_context)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderView:
    try:
        return await service.get(tenant.tenant_id, order_id)
    except OrderNotFound as exc:
        raise HTTPException(status_code=404, detail="order not found") from exc
