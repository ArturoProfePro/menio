"""Сборка POS-адаптера по провайдеру.

Одна точка, где имя провайдера превращается в класс. Её используют и онбординг
(проверить ключ), и резолвер (отдать адаптер для точки), и тесты.
"""

from __future__ import annotations

from app.pos.errors import PosError
from app.pos.iiko import IikoAdapter
from app.pos.port import PosPort
from app.pos.poster import PosterAdapter

SUPPORTED_PROVIDERS = ("poster", "iiko")


class UnsupportedProvider(PosError):
    def __init__(self, provider: str) -> None:
        super().__init__(f"провайдер {provider!r} не поддерживается")
        self.provider = provider


class MissingCredentials(PosError):
    def __init__(self, provider: str, field: str) -> None:
        super().__init__(f"{provider}: не задано поле {field}")
        self.provider = provider


def build_adapter(
    provider: str,
    *,
    base_url: str,
    api_key: str | None = None,
    login: str | None = None,
) -> PosPort:
    """Создаёт адаптер. Секреты не логируются и не попадают в исключения."""

    if provider == "poster":
        if not api_key:
            raise MissingCredentials(provider, "api_key")
        return PosterAdapter(base_url, token=api_key)

    if provider == "iiko":
        api_login = login or api_key
        if not api_login:
            raise MissingCredentials(provider, "api_login")
        return IikoAdapter(base_url, api_login=api_login)

    raise UnsupportedProvider(provider)
