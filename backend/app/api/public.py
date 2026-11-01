"""Публичный API гостя: tenant/theme/menu/order без staff-токена.

Тенант определяется по slug из URL/поддомена. Это единственная точка, где
гость ходит без access-токена; доменные запросы всё равно идут через
tenant_transaction и RLS.

Здесь нет SQL: каталог читает `PublicCatalogService`, заказ — `OrderService`.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.orders import get_order_service
from app.core.errors import OrderNotFound, TenantNotFound, VenueNotFound
from app.menu.cache import MenuCache
from app.menu.catalog import PublicCatalogService
from app.ordering.cart import CartModifiersNotSupported, CartRequest, CartValidationError
from app.ordering.schemas import CreateOrderRequest, OrderView
from app.ordering.service import OrderService

router = APIRouter(prefix="/api/v1/public", tags=["public"])


class PublicVenue(BaseModel):
    id: uuid.UUID
    name: str
    address: str | None
    currency: str


class PublicTheme(BaseModel):
    tokens: dict[str, Any]
    blocks: dict[str, Any]


class PublicTenant(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    venue: PublicVenue
    theme: PublicTheme | None = None


class PublicMenuItem(BaseModel):
    pos_id: str
    name: str
    description: str | None
    price: str
    currency: str
    photo_key: str | None
    category: str | None = None


class PublicMenu(BaseModel):
    tenant_slug: str
    venue_id: uuid.UUID
    items: list[PublicMenuItem]


class PublicOrderRequest(BaseModel):
    tenant_slug: str = Field(min_length=1, max_length=64)
    venue_id: uuid.UUID
    client_order_id: str = Field(min_length=1, max_length=64)
    table_label: str | None = Field(default=None, max_length=32)
    customer_name: str | None = Field(default=None, min_length=2, max_length=40)
    cart: CartRequest


def _catalog(request: Request) -> PublicCatalogService:
    return PublicCatalogService(
        request.app.state.engine,
        MenuCache(getattr(request.app.state, "redis", None)),
    )


@router.get("/tenants/{slug}", response_model=PublicTenant)
async def get_tenant(slug: str, request: Request) -> PublicTenant:
    try:
        view = await _catalog(request).tenant(slug)
    except (TenantNotFound, VenueNotFound) as exc:
        raise HTTPException(status_code=404, detail="tenant not found") from exc

    theme = (
        PublicTheme(tokens=view.tokens or {}, blocks=view.blocks or {})
        if view.tokens is not None or view.blocks is not None
        else None
    )
    return PublicTenant(
        id=view.id,
        slug=view.slug,
        name=view.name,
        venue=PublicVenue(
            id=view.venue.id,
            name=view.venue.name,
            address=view.venue.address,
            currency=view.venue.currency,
        ),
        theme=theme,
    )


@router.get("/tenants/{slug}/menu", response_model=PublicMenu)
async def get_menu(slug: str, request: Request) -> PublicMenu:
    try:
        view = await _catalog(request).menu(slug)
    except (TenantNotFound, VenueNotFound) as exc:
        raise HTTPException(status_code=404, detail="venue not found") from exc

    return PublicMenu(
        tenant_slug=slug,
        venue_id=view.venue_id,
        items=[
            PublicMenuItem(
                pos_id=item.pos_id,
                name=item.name,
                description=item.description,
                price=str(item.price),
                currency=item.currency,
                photo_key=item.photo_key,
                category=item.category,
            )
            for item in view.items
        ],
    )


@router.post("/orders", response_model=OrderView)
async def create_public_order(
    payload: PublicOrderRequest,
    service: Annotated[OrderService, Depends(get_order_service)],
    request: Request,
) -> OrderView:
    catalog = _catalog(request)
    try:
        tenant_id = await catalog.tenant_id(payload.tenant_slug)
    except TenantNotFound as exc:
        raise HTTPException(status_code=404, detail="tenant not found") from exc

    try:
        return await service.create(
            tenant_id,
            CreateOrderRequest(
                client_order_id=payload.client_order_id,
                venue_id=payload.venue_id,
                table_label=payload.table_label,
                customer_name=payload.customer_name,
                cart=payload.cart,
            ),
        )
    except VenueNotFound as exc:
        raise HTTPException(status_code=404, detail="venue not found") from exc
    except CartModifiersNotSupported as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except CartValidationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/tenants/{slug}/orders/{order_id}", response_model=OrderView)
async def get_public_order(
    slug: str,
    order_id: uuid.UUID,
    request: Request,
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderView:
    catalog = _catalog(request)
    try:
        tenant_id = await catalog.tenant_id(slug)
    except TenantNotFound as exc:
        raise HTTPException(status_code=404, detail="tenant not found") from exc

    try:
        return await service.get(tenant_id, order_id)
    except OrderNotFound as exc:
        raise HTTPException(status_code=404, detail="order not found") from exc
