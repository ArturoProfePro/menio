"""Ошибки обмена с POS.

Домен импортирует только этот модуль: конкретный адаптер (Poster, iiko)
остаётся деталью реализации порта. Если завтра появится третий POS, ни
`ordering`, ни `menu` менять не придётся.
"""

from __future__ import annotations


class PosError(Exception):
    """Базовая ошибка интеграции с POS."""


class PosRejected(PosError):
    """POS отказал: 4xx или невалидный ответ. Повтор того же запроса бесполезен."""


class PosUnavailable(PosError):
    """POS недоступен: 5xx, таймаут, транспорт. Заказ сохраняем и повторяем позже."""

    def __init__(self, message: str, *, client_order_id: str | None = None) -> None:
        super().__init__(message)
        self.client_order_id = client_order_id
