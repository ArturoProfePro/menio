#!/usr/bin/env python3
"""B-02 self-test: поднимает mock-pos в процессе и проверяет все сценарии.

Запуск: ``python3 mocks/selftest.py``. Зависимостей нет — только stdlib.
"""

from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from server import build_server

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _request(
    base: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: float = 2.0,
) -> tuple[int, Any]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        base + path,
        data=body,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, json.loads(response.read())


def _post(base: str, path: str, payload: dict[str, Any]) -> tuple[int, Any]:
    return _request(base, path, method="POST", payload=payload)


def _expect_500(base: str, path: str) -> None:
    try:
        _request(base, path)
    except urllib.error.HTTPError as exc:
        assert exc.code == 500, exc.code
        return
    raise AssertionError(f"{path}: ожидали 500")


def main() -> int:
    server = build_server("127.0.0.1", 0, FIXTURES, timeout_seconds=0.2)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    try:
        status, health = _request(base, "/healthz")
        assert status == 200 and health["status"] == "ok"

        status, poster_menu = _request(base, "/poster/api/v1/menu")
        assert status == 200 and len(poster_menu["items"]) == 3

        status, iiko_menu = _request(base, "/iiko/api/1/nomenclature")
        assert status == 200 and len(iiko_menu["products"]) == 3

        _expect_500(base, "/poster/api/v1/menu?scenario=500")

        status, empty_menu = _request(base, "/poster/api/v1/menu?scenario=empty")
        assert status == 200 and empty_menu["items"] == []
        status, empty_iiko = _request(base, "/iiko/api/1/nomenclature?scenario=empty")
        assert status == 200 and empty_iiko["products"] == []

        status, stop_menu = _request(base, "/poster/api/v1/menu?scenario=stop_list")
        assert any(item["is_stop_list"] for item in stop_menu["items"])
        status, stop_list = _request(base, "/poster/api/v1/stop-list")
        assert stop_list["items"][0]["is_stop_list"] is True

        order_payload = {
            "client_order_id": "selftest-1",
            "items": [{"pos_id": "p-1", "quantity": 1}],
        }
        status, first = _post(base, "/poster/api/v1/orders", order_payload)
        status, second = _post(base, "/poster/api/v1/orders", order_payload)
        assert first["pos_order_id"] == second["pos_order_id"]
        assert second["duplicate"] is True

        status, state = _request(base, "/mock/state")
        assert state["orders_count"] == 1

        status, duplicate = _post(
            base,
            "/poster/api/v1/orders?scenario=duplicate",
            {"client_order_id": "selftest-2"},
        )
        assert duplicate["duplicate"] is True

        status, order_status = _request(base, f"/poster/api/v1/orders/{first['pos_order_id']}")
        assert status == 200 and order_status["status"] == "accepted"

        status, iiko_order = _post(
            base,
            "/iiko/api/1/order/create",
            {"order": {"client_order_id": "selftest-iiko"}},
        )
        assert iiko_order["pos_order_id"].startswith("iiko-")

        try:
            _request(base, "/poster/api/v1/menu?scenario=timeout", timeout=0.05)
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        else:
            raise AssertionError("timeout scenario не привёл к таймауту клиента")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    print("mock-pos selftest: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
