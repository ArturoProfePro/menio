"""Серверная валидация корзины.

Цена, валюта и доступность берутся только из БД. Любая цена, присланная
клиентом (``client_unit_price``), игнорируется — это и есть защита от подмены.

Модификаторы в C-05 не участвуют в цене: в схеме БД пока нет таблиц
модификаторов. Их ids принимаются и сохраняются на будущее, но сумма считается
по базовой цене позиции. Это осознанная граница до появления схемы модификаторов.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.tenancy.context import tenant_transaction


class CartLineRequest(BaseModel):
    pos_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(ge=1, le=99)
    modifier_option_ids: list[str] = Field(default_factory=list, max_length=32)
    # Принимаем, чтобы явно показать: сервер это поле не использует.
    client_unit_price: Decimal | None = None

    @field_validator("client_unit_price", mode="before")
    @classmethod
    def reject_float_price(cls, value: object) -> object:
        if isinstance(value, float):
            raise ValueError("цена передаётся строкой/Decimal, не float")
        return value


class CartRequest(BaseModel):
    lines: list[CartLineRequest] = Field(min_length=1)


class CartLineResult(BaseModel):
    menu_item_id: uuid.UUID
    pos_id: str
    name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    currency: str


class ValidatedCart(BaseModel):
    lines: list[CartLineResult]
    total: Decimal
    currency: str


class CartValidationError(Exception):
    """Корзина не прошла серверную проверку."""


class CartItemUnavailable(CartValidationError):
    def __init__(self, pos_id: str, reason: str) -> None:
        self.pos_id = pos_id
        self.reason = reason
        super().__init__(f"позиция {pos_id} недоступна: {reason}")


class CartCurrencyMismatch(CartValidationError):
    def __init__(self, currency: str, other: str) -> None:
        super().__init__(f"валюты в корзине не совпадают: {currency} и {other}")


class CartModifiersNotSupported(CartValidationError):
    """Модификаторы заявлены в контракте, но не считаются в цене.

    Пока в схеме БД нет опций и их цен, принимать их молча нельзя: сумма на
    экране и сумма в заказе разойдутся. Поэтому — явная ошибка, а не тихое
    игнорирование.
    """

    def __init__(self) -> None:
        super().__init__("модификаторы пока не поддерживаются: уберите modifier_option_ids")


class CartService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def validate(
        self,
        tenant_id: uuid.UUID,
        venue_id: uuid.UUID,
        request: CartRequest,
    ) -> ValidatedCart:
        async with tenant_transaction(self._engine, tenant_id) as conn:
            return await self.validate_in_connection(conn, venue_id, request)

    async def validate_in_connection(
        self,
        conn: AsyncConnection,
        venue_id: uuid.UUID,
        request: CartRequest,
    ) -> ValidatedCart:
        """Валидация внутри уже открытой транзакции заказа (без TOCTOU-окна)."""

        for line in request.lines:
            if line.modifier_option_ids:
                raise CartModifiersNotSupported()

        pos_ids = sorted({line.pos_id for line in request.lines})

        rows = (
            (
                await conn.execute(
                    text(
                        """
                        select id, pos_id, name, price, currency, is_active, is_stop_list
                        from menu_item
                        where venue_id = :venue_id
                          and pos_id = any(:pos_ids)
                        """
                    ),
                    {"venue_id": venue_id, "pos_ids": pos_ids},
                )
            )
            .mappings()
            .all()
        )

        by_pos_id = {str(row["pos_id"]): row for row in rows}
        currency: str | None = None
        lines: list[CartLineResult] = []

        for line in request.lines:
            row = by_pos_id.get(line.pos_id)
            if row is None:
                raise CartItemUnavailable(line.pos_id, "not_found")
            if not row["is_active"]:
                raise CartItemUnavailable(line.pos_id, "inactive")
            if row["is_stop_list"]:
                raise CartItemUnavailable(line.pos_id, "stop_list")

            item_currency = str(row["currency"])
            if currency is None:
                currency = item_currency
            elif item_currency != currency:
                raise CartCurrencyMismatch(currency, item_currency)

            unit_price = Decimal(row["price"])
            lines.append(
                CartLineResult(
                    menu_item_id=row["id"],
                    pos_id=line.pos_id,
                    name=str(row["name"]),
                    quantity=line.quantity,
                    unit_price=unit_price,
                    line_total=unit_price * line.quantity,
                    currency=item_currency,
                )
            )

        total = sum((line.line_total for line in lines), Decimal("0"))
        return ValidatedCart(lines=lines, total=total, currency=currency or "KZT")
