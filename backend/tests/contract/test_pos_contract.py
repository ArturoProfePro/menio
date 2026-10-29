"""B-03: единый контракт POS-адаптера против mock-pos.

Suite не знает, Poster это, iiko или reference: он получает ``PosPort`` из
реестра и проверяет одинаковые свойства.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from app import pos as pos_package
from app.pos import PosOrder, PosOrderLine, PosPort, StopListItem, StopListUpdate
from registry import ADAPTER_FACTORIES


def _order() -> PosOrder:
    line = PosOrderLine(
        pos_id="p-1",
        name="Цезарь",
        price="2900.00",
        quantity=1,
        currency="KZT",
    )
    return PosOrder(
        client_order_id="contract-1",
        table_label="1",
        items=(line,),
        total="2900.00",
        currency="KZT",
    )


async def test_capabilities_are_declared(adapter: PosPort) -> None:
    assert isinstance(adapter, PosPort)
    flags = adapter.capabilities
    assert isinstance(flags.ordering, bool)
    assert isinstance(flags.stop_list, bool)
    assert isinstance(flags.modifiers, bool)
    assert isinstance(flags.fiscal, bool)


async def test_pull_menu_returns_valid_dto(adapter: PosPort) -> None:
    menu = await adapter.pull_menu()

    assert len(menu.categories) == 2
    assert len(menu.items) == 3
    first = menu.items[0]
    assert first is not None
    assert menu.item(first.pos_id) is not None
    assert menu.item("missing") is None
    assert all(item.currency == "KZT" for item in menu.items)
    assert all(item.price >= 0 for item in menu.items)


async def test_push_order_is_idempotent_and_status_is_readable(adapter: PosPort) -> None:
    order = _order()

    first = await adapter.push_order(order)
    second = await adapter.push_order(order)

    assert first.pos_order_id == second.pos_order_id
    assert first.status == "accepted"

    status = await adapter.get_order_status(first.pos_order_id)
    assert status.pos_order_id == first.pos_order_id
    assert status.status == "accepted"


async def test_empty_menu_is_not_an_error(adapter: PosPort, mock_pos: object) -> None:
    mock_pos.set_scenario("empty")  # type: ignore[attr-defined]

    menu = await adapter.pull_menu()
    assert menu.is_empty


async def test_stop_list_scenario_marks_menu_item(adapter: PosPort, mock_pos: object) -> None:
    mock_pos.set_scenario("stop_list")  # type: ignore[attr-defined]

    menu = await adapter.pull_menu()
    stopped = [item for item in menu.items if item.is_stop_list]
    assert len(stopped) == 1
    assert stopped[0].pos_id == menu.items[0].pos_id


async def test_on_stop_list_returns_normalized_update(adapter: PosPort) -> None:
    update = StopListUpdate(items=(StopListItem(pos_id="p-1", reason="нет ингредиента"),))

    result = await adapter.on_stop_list(update)
    assert result == update


def test_adapter_packages_are_registered() -> None:
    pos_dir = Path(pos_package.__file__).resolve().parent
    adapter_packages = {
        path.name
        for path in pos_dir.iterdir()
        if path.is_dir() and not path.name.startswith("_") and path.name != "__pycache__"
    }

    missing = adapter_packages - set(ADAPTER_FACTORIES)
    assert not missing, (
        f"адаптеры без контрактного suite: {sorted(missing)}. "
        "Добавь фабрику в backend/tests/contract/registry.py"
    )

    extra = set(ADAPTER_FACTORIES) - adapter_packages - {"reference"}
    assert not extra, f"в реестре есть фабрики без пакета адаптера: {sorted(extra)}"


@pytest.mark.parametrize("factory_name", sorted(ADAPTER_FACTORIES))
def test_registry_contains_factory(factory_name: str) -> None:
    assert callable(ADAPTER_FACTORIES[factory_name])
