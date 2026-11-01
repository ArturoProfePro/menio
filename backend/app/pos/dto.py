"""DTO POS-порта: меню, заказ, статус, стоп-лист.

Деньги — только ``Decimal``; ``float`` отклоняется до конвертации, иначе
0.1 + 0.2 превращается в расхождение в чеке. Валюта обязательна и нормализуется
в верхний регистр (KZT, USD).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CURRENCY_PATTERN = r"^[A-Z]{3}$"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _as_decimal(value: Any) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("деньги передаются Decimal или строкой, не float")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("неверное денежное значение") from exc


def _normalize_currency(value: str) -> str:
    currency = value.strip().upper()
    if len(currency) != 3 or not currency.isalpha():
        raise ValueError("валюта — три буквы, например KZT")
    return currency


class PosCapabilities(_Frozen):
    """Что адаптер реально умеет. Флаги не выводятся из названия провайдера."""

    ordering: bool = False
    stop_list: bool = False
    modifiers: bool = False
    fiscal: bool = False


class PosMenuCategory(_Frozen):
    pos_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    sort_order: int = 0
    is_active: bool = True


class PosMenuItem(_Frozen):
    pos_id: str = Field(min_length=1, max_length=64)
    category_pos_id: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    price: Decimal = Field(ge=0)
    currency: str = Field(pattern=CURRENCY_PATTERN)
    ntin: str | None = Field(default=None, max_length=32)
    photo_key: str | None = None
    is_stop_list: bool = False
    is_active: bool = True

    @field_validator("price", mode="before")
    @classmethod
    def parse_price(cls, value: Any) -> Decimal:
        return _as_decimal(value)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return _normalize_currency(value)


class PosMenu(_Frozen):
    categories: tuple[PosMenuCategory, ...] = ()
    items: tuple[PosMenuItem, ...] = ()

    @model_validator(mode="after")
    def unique_pos_ids(self) -> Self:
        category_ids = [category.pos_id for category in self.categories]
        item_ids = [item.pos_id for item in self.items]
        if len(category_ids) != len(set(category_ids)):
            raise ValueError("дубли category.pos_id в меню")
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("дубли item.pos_id в меню")
        return self

    def item(self, pos_id: str) -> PosMenuItem | None:
        return next((item for item in self.items if item.pos_id == pos_id), None)

    @property
    def is_empty(self) -> bool:
        return not self.categories and not self.items


class PosModifier(_Frozen):
    pos_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    price: Decimal = Field(default=Decimal("0"), ge=0)

    @field_validator("price", mode="before")
    @classmethod
    def parse_price(cls, value: Any) -> Decimal:
        return _as_decimal(value)


class PosOrderLine(_Frozen):
    pos_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    price: Decimal = Field(ge=0)
    quantity: int = Field(gt=0)
    currency: str = Field(pattern=CURRENCY_PATTERN)
    modifiers: tuple[PosModifier, ...] = ()

    @field_validator("price", mode="before")
    @classmethod
    def parse_price(cls, value: Any) -> Decimal:
        return _as_decimal(value)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return _normalize_currency(value)

    @property
    def unit_price(self) -> Decimal:
        return self.price + sum((modifier.price for modifier in self.modifiers), Decimal("0"))

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity


class PosOrder(_Frozen):
    client_order_id: str = Field(min_length=1, max_length=64)
    table_label: str | None = Field(default=None, max_length=32)
    customer_name: str | None = Field(default=None, max_length=40)
    items: tuple[PosOrderLine, ...]
    total: Decimal = Field(ge=0)
    currency: str = Field(pattern=CURRENCY_PATTERN)

    @field_validator("total", mode="before")
    @classmethod
    def parse_total(cls, value: Any) -> Decimal:
        return _as_decimal(value)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return _normalize_currency(value)

    @model_validator(mode="after")
    def consistent_money(self) -> Self:
        if not self.items:
            raise ValueError("заказ без позиций")
        if any(line.currency != self.currency for line in self.items):
            raise ValueError("валюта позиции не совпадает с валютой заказа")
        expected = sum((line.line_total for line in self.items), Decimal("0"))
        if expected != self.total:
            raise ValueError("total не равен сумме позиций")
        return self


class PosOrderResult(_Frozen):
    pos_order_id: str = Field(min_length=1, max_length=64)
    status: str = Field(min_length=1, max_length=32)
    external_number: str | None = Field(default=None, max_length=64)


class PosOrderStatus(_Frozen):
    pos_order_id: str = Field(min_length=1, max_length=64)
    status: str = Field(min_length=1, max_length=32)
    updated_at: datetime | None = None


class StopListItem(_Frozen):
    pos_id: str = Field(min_length=1, max_length=64)
    is_stop_list: bool = True
    reason: str | None = Field(default=None, max_length=255)


class StopListUpdate(_Frozen):
    items: tuple[StopListItem, ...]
    received_at: datetime | None = None

    @model_validator(mode="after")
    def unique_pos_ids(self) -> Self:
        ids = [item.pos_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("дубли pos_id в стоп-листе")
        return self
