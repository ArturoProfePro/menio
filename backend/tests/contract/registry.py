"""Реестр адаптеров для контрактного suite.

Новый пакет в ``app/pos/<provider>/`` обязан добавить фабрику сюда. Иначе
``test_adapter_packages_are_registered`` упадёт и адаптер не смержится.
"""

from __future__ import annotations

from collections.abc import Callable

from app.pos import PosPort
from app.pos.iiko import IikoAdapter
from app.pos.poster import PosterAdapter
from reference_adapter import ReferenceAdapter

AdapterFactory = Callable[[str], PosPort]

ADAPTER_FACTORIES: dict[str, AdapterFactory] = {
    "reference": ReferenceAdapter,
    "poster": PosterAdapter,
    "iiko": lambda base_url: IikoAdapter(base_url, api_login="mock-login"),
}
