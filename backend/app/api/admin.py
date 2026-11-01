"""Админские API кабинета: меню, история, аналитика, онбординг, темы."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

from app.analytics import AnalyticsFilter, AnalyticsService, AnalyticsSummary
from app.api.orders import get_order_service
from app.core.tenancy.settings import get_tenancy_settings
from app.menu.admin import MenuAdminService, MenuItemNotFound, MenuItemPatch, MenuItemView
from app.menu.cache import MenuCache
from app.ordering.export import OrderFilter, OrderHistoryRow, OrderHistoryService
from app.ordering.schemas import OrderView
from app.ordering.service import OrderNotFound, OrderService
from app.pos.factory import build_adapter
from app.tenancy.dependencies import require_staff
from app.tenancy.onboarding import (
    ConnectRequest,
    OnboardingError,
    OnboardingResult,
    OnboardingService,
    PosCredentials,
    get_secret_box,
)
from app.tenancy.theme import ThemeDraft, ThemeNotFound, ThemeService, ThemeView
from app.tenancy.tokens import StaffPrincipal

router = APIRouter(prefix="/api/v1/tenancy", tags=["admin"])


@router.get("/menu", response_model=list[MenuItemView])
async def list_menu(
    venue_id: uuid.UUID,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> list[MenuItemView]:
    return await MenuAdminService(request.app.state.engine).list_items(principal.tenant_id, venue_id)


@router.patch("/menu/{pos_id}", response_model=MenuItemView)
async def update_menu(
    pos_id: str,
    venue_id: uuid.UUID,
    payload: MenuItemPatch,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> MenuItemView:
    try:
        return await MenuAdminService(request.app.state.engine).update_item(
            principal.tenant_id, venue_id, pos_id, payload
        )
    except MenuItemNotFound as exc:
        raise HTTPException(status_code=404, detail="menu item not found") from exc


@router.get("/orders", response_model=list[OrderHistoryRow])
async def list_orders(
    date_from: date,
    date_to: date,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
    venue_id: uuid.UUID | None = None,
    status: str | None = None,
    table_label: str | None = None,
) -> list[OrderHistoryRow]:
    return await OrderHistoryService(request.app.state.engine).list(
        principal.tenant_id,
        OrderFilter(
            date_from=date_from,
            date_to=date_to,
            venue_id=venue_id,
            status=status,
            table_label=table_label,
        ),
    )


@router.get("/orders/export.csv")
async def export_orders(
    date_from: date,
    date_to: date,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
    venue_id: uuid.UUID | None = None,
    status: str | None = None,
    table_label: str | None = None,
) -> Response:
    service = OrderHistoryService(request.app.state.engine)
    rows = await service.list(
        principal.tenant_id,
        OrderFilter(
            date_from=date_from,
            date_to=date_to,
            venue_id=venue_id,
            status=status,
            table_label=table_label,
        ),
    )
    return Response(
        content=service.to_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="orders.csv"'},
    )


@router.get("/orders/{order_id}", response_model=OrderView)
async def get_order_detail(
    order_id: uuid.UUID,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderView:
    try:
        return await service.get(principal.tenant_id, order_id)
    except OrderNotFound as exc:
        raise HTTPException(status_code=404, detail="order not found") from exc


@router.get("/analytics", response_model=AnalyticsSummary)
async def analytics(
    date_from: date,
    date_to: date,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
    venue_id: uuid.UUID | None = None,
) -> AnalyticsSummary:
    return await AnalyticsService(request.app.state.engine).summary(
        principal.tenant_id,
        AnalyticsFilter(date_from=date_from, date_to=date_to, venue_id=venue_id),
    )


class OnboardingRequest(BaseModel):
    provider: str = Field(pattern=r"^(poster|iiko)$")
    venue_id: uuid.UUID
    base_url: str = Field(min_length=1, max_length=2048)
    api_key: str = Field(min_length=1, max_length=2048)


@router.post("/onboarding", response_model=OnboardingResult)
async def onboarding(
    payload: OnboardingRequest,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> OnboardingResult:
    adapter = build_adapter(
        payload.provider,
        base_url=payload.base_url,
        api_key=payload.api_key,
    )
    try:
        return await OnboardingService(
            request.app.state.engine,
            get_secret_box(),
            MenuCache(getattr(request.app.state, "redis", None)),
        ).connect(
            principal.tenant_id,
            ConnectRequest(
                provider=payload.provider,
                venue_id=payload.venue_id,
                credentials=PosCredentials(
                    api_key=SecretStr(payload.api_key),
                    base_url=payload.base_url,
                ),
            ),
            adapter,
        )
    except OnboardingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _theme_service(request: Request) -> ThemeService:
    secret = get_tenancy_settings().secret_key.get_secret_value()
    if not secret:
        raise HTTPException(status_code=503, detail="theme preview is not configured")
    return ThemeService(request.app.state.engine, secret)


@router.get("/theme", response_model=ThemeView)
async def current_theme(
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> ThemeView:
    try:
        return await _theme_service(request).get_published(principal.tenant_id)
    except ThemeNotFound as exc:
        raise HTTPException(status_code=404, detail="theme not found") from exc


@router.post("/theme/draft", response_model=ThemeView)
async def save_theme_draft(
    payload: ThemeDraft,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> ThemeView:
    return await _theme_service(request).save_draft(principal.tenant_id, payload)


@router.post("/theme/publish/{version}", response_model=ThemeView)
async def publish_theme(
    version: int,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> ThemeView:
    try:
        return await _theme_service(request).publish(principal.tenant_id, version)
    except ThemeNotFound as exc:
        raise HTTPException(status_code=404, detail="theme version not found") from exc


@router.post("/theme/rollback", response_model=ThemeView)
async def rollback_theme(
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> ThemeView:
    try:
        return await _theme_service(request).rollback(principal.tenant_id)
    except ThemeNotFound as exc:
        raise HTTPException(status_code=404, detail="previous theme not found") from exc


class PreviewLink(BaseModel):
    token: str


@router.get("/theme/preview/{version}", response_model=PreviewLink)
async def preview_theme(
    version: int,
    principal: Annotated[StaffPrincipal, Depends(require_staff)],
    request: Request,
) -> PreviewLink:
    return PreviewLink(token=_theme_service(request).preview_token(principal.tenant_id, version))
