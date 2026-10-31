"""Pydantic-схемы заказа: вход чекаута и ответ гостю."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.ordering.cart import CartRequest


class CreateOrderRequest(BaseModel):
    client_order_id: str = Field(min_length=1, max_length=64)
    venue_id: uuid.UUID
    table_label: str | None = Field(default=None, max_length=32)
    customer_name: str | None = Field(default=None, min_length=2, max_length=40)
    cart: CartRequest


class OrderLineView(BaseModel):
    menu_item_id: uuid.UUID
    pos_id: str
    name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    currency: str


class OrderView(BaseModel):
    id: uuid.UUID
    client_order_id: str
    status: str
    total: Decimal
    currency: str
    pos_order_id: str | None
    table_label: str | None
    customer_name: str | None = None
    created_at: datetime
    lines: list[OrderLineView] = Field(default_factory=list)
