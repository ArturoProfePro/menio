"""Доменные ошибки, не привязанные к HTTP.

Роуты превращают их в коды ответа, сервисы бросают — и никто не импортирует
`HTTPException` из домена.
"""

from __future__ import annotations


class DomainError(Exception):
    """Базовая ошибка домена."""


class TenantNotFound(DomainError):
    def __init__(self, slug: str) -> None:
        super().__init__(f"тенант {slug!r} не найден")
        self.slug = slug


class VenueNotFound(DomainError):
    def __init__(self, value: object) -> None:
        super().__init__(f"точка {value!r} не найдена")
        self.value = value


class OrderNotFound(DomainError):
    def __init__(self, value: object) -> None:
        super().__init__(f"заказ {value!r} не найден")
        self.value = value
