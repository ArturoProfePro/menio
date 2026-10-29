"""Контракт POS-адаптера.

``ordering`` не знает про Poster/iiko: он видит только этот протокол. Адаптер
объявляет capability flags и не притворяется, что умеет больше, чем умеет.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.pos.dto import (
    PosCapabilities,
    PosMenu,
    PosOrder,
    PosOrderResult,
    PosOrderStatus,
    StopListUpdate,
)


@runtime_checkable
class PosPort(Protocol):
    @property
    def capabilities(self) -> PosCapabilities:
        """Флаги: ordering, stop_list, modifiers, fiscal."""

    async def pull_menu(self) -> PosMenu:
        """Забрать категории и позиции меню из POS."""

    async def push_order(self, order: PosOrder) -> PosOrderResult:
        """Отправить заказ в POS. Идемпотентность — по client_order_id."""

    async def get_order_status(self, pos_order_id: str) -> PosOrderStatus:
        """Прочитать текущий статус заказа в POS."""

    async def on_stop_list(self, update: StopListUpdate) -> StopListUpdate:
        """Принять событие стоп-листа от POS и вернуть нормализованный вид."""
