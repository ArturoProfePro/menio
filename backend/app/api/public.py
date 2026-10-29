"""Публичный API гостя: tenant/theme/menu/order без staff-токена.

Тенант определяется по slug из URL/поддомена. Это единственная точка, где
гость ходит без access-токена; доменные запросы всё равно идут через
tenant_transaction и RLS.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core.tenancy.context import tenant_transaction
from app.menu.sync import GuestMenuItem, MenuSyncService
from app.ordering.api import get_order_service
from app.ordering.cart import CartRequest, CartValidationError
from app.ordering.schemas import OrderView
from app.ordering.service import OrderNotFound, OrderService, VenueNotFound
from app.tenancy.directory import find_tenant_id_by_slug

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
    cart: CartRequest


async def _tenant_id(request: Request, slug: str) -> uuid.UUID:
    tenant_id = await find_tenant_id_by_slug(request.app.state.engine, slug.lower())
    if tenant_id is None:
        raise HTTPException(status_code=404, detail="tenant not found")
    return tenant_id


@router.get("/tenants/{slug}", response_model=PublicTenant)
async def get_tenant(slug: str, request: Request) -> PublicTenant:
    tenant_id = await _tenant_id(request, slug)

    async with tenant_transaction(request.app.state.engine, tenant_id) as conn:
        tenant = (
            (
                await conn.execute(
                    text("select id, slug, name from tenant where id = :id"),
                    {"id": tenant_id},
                )
            )
            .mappings()
            .one()
        )
        venue = (
            (
                await conn.execute(
                    text(
                        """
                        select id, name, address, currency
                        from venue order by created_at limit 1
                        """
                    )
                )
            )
            .mappings()
            .first()
        )
        if venue is None:
            raise HTTPException(status_code=404, detail="venue not found")

        theme = (
            (
                await conn.execute(
                    text(
                        """
                        select tokens, blocks from theme
                        where status = 'published'
                        order by version desc limit 1
                        """
                    )
                )
            )
            .mappings()
            .first()
        )

    return PublicTenant(
        id=tenant["id"],
        slug=str(tenant["slug"]),
        name=str(tenant["name"]),
        venue=PublicVenue(
            id=venue["id"],
            name=str(venue["name"]),
            address=venue["address"],
            currency=str(venue["currency"]),
        ),
        theme=PublicTheme(tokens=theme["tokens"], blocks=theme["blocks"]) if theme else None,
    )


@router.get("/tenants/{slug}/menu", response_model=PublicMenu)
async def get_menu(slug: str, request: Request) -> PublicMenu:
    tenant_id = await _tenant_id(request, slug)
    async with tenant_transaction(request.app.state.engine, tenant_id) as conn:
        venue_id = (
            await conn.execute(text("select id from venue order by created_at limit 1"))
        ).scalar_one_or_none()
    if venue_id is None:
        raise HTTPException(status_code=404, detail="venue not found")

    items: tuple[GuestMenuItem, ...] = await MenuSyncService(request.app.state.engine).get_public_menu(
        tenant_id, venue_id
    )

    return PublicMenu(
        tenant_slug=slug,
        venue_id=venue_id,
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
            for item in items
        ],
    )


@router.post("/orders", response_model=OrderView)
async def create_public_order(
    payload: PublicOrderRequest,
    service: Annotated[OrderService, Depends(get_order_service)],
    request: Request,
) -> OrderView:
    tenant_id = await _tenant_id(request, payload.tenant_slug)
    from app.ordering.schemas import CreateOrderRequest

    try:
        return await service.create(
            tenant_id,
            CreateOrderRequest(
                client_order_id=payload.client_order_id,
                venue_id=payload.venue_id,
                table_label=payload.table_label,
                cart=payload.cart,
            ),
        )
    except VenueNotFound as exc:
        raise HTTPException(status_code=404, detail="venue not found") from exc
    except CartValidationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/tenants/{slug}/orders/{order_id}", response_model=OrderView)
async def get_public_order(
    slug: str,
    order_id: uuid.UUID,
    request: Request,
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderView:
    tenant_id = await _tenant_id(request, slug)
    try:
        return await service.get(tenant_id, order_id)
    except OrderNotFound as exc:
        raise HTTPException(status_code=404, detail="order not found") from exc
