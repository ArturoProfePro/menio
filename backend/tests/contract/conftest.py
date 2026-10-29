"""Общие фикстуры контрактного suite: mock-pos, адаптер, сброс состояния."""

from __future__ import annotations

import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from app.pos import PosPort

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mocks.server import MockPosServer, build_server  # noqa: E402
from registry import ADAPTER_FACTORIES  # noqa: E402


@dataclass
class MockPos:
    server: MockPosServer
    base_url: str

    def set_scenario(self, scenario: str) -> None:
        with self.server.state.lock:
            self.server.state.scenario = scenario


@pytest.fixture(scope="session")
def mock_pos() -> Iterator[MockPos]:
    server = build_server(
        "127.0.0.1",
        0,
        fixtures_dir=ROOT / "mocks" / "fixtures",
        timeout_seconds=0.2,
    )
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield MockPos(server=server, base_url=f"http://127.0.0.1:{port}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.fixture(autouse=True)
def _reset_mock(mock_pos: MockPos) -> None:
    mock_pos.server.state.reset()


@pytest.fixture(params=sorted(ADAPTER_FACTORIES), ids=sorted(ADAPTER_FACTORIES))
def adapter(request: pytest.FixtureRequest, mock_pos: MockPos) -> PosPort:
    factory = ADAPTER_FACTORIES[request.param]
    return factory(mock_pos.base_url)
