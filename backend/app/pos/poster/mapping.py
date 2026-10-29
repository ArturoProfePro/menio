"""Маппинг ответов Poster в DTO порта.

Здесь нет знания про HTTP и ретраи — только преобразование данных.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from app.pos.dto import (
    PosMenu,
    PosMenuCategory,
    PosMenuItem,
    PosOrderResult,
    PosOrderStatus,
    StopListItem,
    StopListUpdate,
)


def map_menu(payload: Mapping[str, Any]) -> PosMenu:
    categories = tuple(
        PosMenuCategory(
            pos_id=str(row["pos_id"]),
            name=str(row["name"]),
            sort_order=int(row.get("sort_order", 0)),
            is_active=bool(row.get("is_active", True)),
        )
        for row in payload.get("categories", [])
    )
    items = tuple(
        PosMenuItem(
            pos_id=str(row["pos_id"]),
            category_pos_id=row.get("category_pos_id"),
            name=str(row["name"]),
            description=row.get("description"),
            price=row["price"],
            currency=str(row["currency"]),
            ntin=row.get("ntin"),
            photo_key=row.get("photo_key"),
            is_stop_list=bool(row.get("is_stop_list", False)),
            is_active=bool(row.get("is_active", True)),
        )
        for row in payload.get("items", [])
    )
    return PosMenu(categories=categories, items=items)


def map_order_result(payload: Mapping[str, Any]) -> PosOrderResult:
    return PosOrderResult(
        pos_order_id=str(payload["pos_order_id"]),
        status=str(payload["status"]),
        external_number=payload.get("external_number"),
    )


def map_order_status(payload: Mapping[str, Any]) -> PosOrderStatus:
    updated_at = payload.get("updated_at")
    parsed_at: datetime | None = None
    if isinstance(updated_at, str):
        parsed_at = datetime.fromisoformat(updated_at)
    return PosOrderStatus(
        pos_order_id=str(payload["pos_order_id"]),
        status=str(payload["status"]),
        updated_at=parsed_at,
    )


def map_stop_list(payload: Mapping[str, Any]) -> StopListUpdate:
    items = payload.get("items", [])
    return StopListUpdate(
        items=tuple(
            StopListItem(
                pos_id=str(row["pos_id"]),
                is_stop_list=bool(row.get("is_stop_list", True)),
                reason=row.get("reason"),
            )
            for row in items
        )
    )
