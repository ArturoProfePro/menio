"""Управление меню из кабинета: цена, стоп-лист, скрытие.

Изменения идут через ``audited_change`` (A-09) и сразу видны гостю: C-05
читает меню из БД без кэша.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.audit import AuditEvent, audited_change
from app.core.tenancy.context import tenant_transaction


class MenuItemNotFound(Exception):
    pass


class MenuItemPatch(BaseModel):
    price: Decimal | None = Field(default=None, ge=0)
    is_stop_list: bool | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def at_least_one(self) -> MenuItemPatch:
        if self.price is None and self.is_stop_list is None and self.is_active is None:
            raise ValueError("нужно изменить хотя бы одно поле")
        return self


class MenuItemView(BaseModel):
    id: uuid.UUID
    pos_id: str
    name: str
    price: Decimal
    currency: str
    is_stop_list: bool
    is_active: bool


class MenuAdminService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def list_items(self, tenant_id: uuid.UUID, venue_id: uuid.UUID) -> list[MenuItemView]:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            """
                            select id, pos_id, name, price, currency, is_stop_list, is_active
                            from menu_item
                            where venue_id = :venue_id
                            order by name
                            """
                        ),
                        {"venue_id": venue_id},
                    )
                )
                .mappings()
                .all()
            )
        return [self._view(row) for row in rows]

    async def update_item(
        self,
        tenant_id: uuid.UUID,
        venue_id: uuid.UUID,
        pos_id: str,
        patch: MenuItemPatch,
    ) -> MenuItemView:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            async with audited_change(
                conn,
                AuditEvent(
                    tenant_id=tenant_id,
                    action="update",
                    entity="menu_item",
                    entity_id=pos_id,
                    payload=patch.model_dump(mode="json", exclude_none=True),
                ),
            ):
                row = (
                    (
                        await conn.execute(
                            text(
                                """
                                update menu_item
                                set price = coalesce(:price, price),
                                    is_stop_list = coalesce(:is_stop_list, is_stop_list),
                                    is_active = coalesce(:is_active, is_active),
                                    updated_at = now()
                                where venue_id = :venue_id and pos_id = :pos_id
                                returning id, pos_id, name, price, currency,
                                          is_stop_list, is_active
                                """
                            ),
                            {
                                "price": patch.price,
                                "is_stop_list": patch.is_stop_list,
                                "is_active": patch.is_active,
                                "venue_id": venue_id,
                                "pos_id": pos_id,
                            },
                        )
                    )
                    .mappings()
                    .first()
                )
                if row is None:
                    raise MenuItemNotFound(pos_id)

        return self._view(row)

    @staticmethod
    def _view(row: object) -> MenuItemView:
        item = row
        return MenuItemView(
            id=item["id"],  # type: ignore[index]
            pos_id=str(item["pos_id"]),  # type: ignore[index]
            name=str(item["name"]),  # type: ignore[index]
            price=Decimal(item["price"]),  # type: ignore[index]
            currency=str(item["currency"]),  # type: ignore[index]
            is_stop_list=bool(item["is_stop_list"]),  # type: ignore[index]
            is_active=bool(item["is_active"]),  # type: ignore[index]
        )
