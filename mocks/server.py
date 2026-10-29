#!/usr/bin/env python3
"""Mock POS: Poster + iiko, фикстуры и сценарии сбоев.

Только stdlib, чтобы образ не тянул зависимости. Один процесс обслуживает оба
провайдера и управляемый набор сбоев:

    scenario=500       — 500 до любого обработчика
    scenario=timeout   — пауза timeout_seconds, клиент должен уйти по таймауту
    scenario=empty     — пустое меню
    scenario=stop_list — позиция из стоп-листа помечена в меню
    scenario=duplicate — заказ получает duplicate=true и фиксированный id

Сценарий задаётся query-параметром, заголовком X-Mock-Scenario или глобально
через POST /mock/scenario. Дубль заказа по client_order_id — всегда, независимо
от сценария.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

SCENARIOS = {"ok", "500", "timeout", "empty", "stop_list", "duplicate"}


class MockState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.scenario = "ok"
        self.counter = 0
        self.orders: dict[str, dict[str, Any]] = {}
        self.by_pos_id: dict[str, dict[str, Any]] = {}

    def reset(self) -> None:
        with self.lock:
            self.scenario = "ok"
            self.counter = 0
            self.orders.clear()
            self.by_pos_id.clear()


class MockPosServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address: tuple[str, int],
        fixtures_dir: Path,
        timeout_seconds: float = 10.0,
    ) -> None:
        super().__init__(address, MockHandler)
        self.fixtures_dir = fixtures_dir
        self.timeout_seconds = timeout_seconds
        self.state = MockState()

    def fixture(self, name: str) -> Any:
        path = self.fixtures_dir / f"{name}.json"
        return json.loads(path.read_text(encoding="utf-8"))


class MockHandler(BaseHTTPRequestHandler):
    server: MockPosServer

    def log_message(self, format: str, *args: object) -> None:
        # Одна строка на запрос, без тел и заголовков.
        print(f"mock-pos {self.address_string()} {format % args}", flush=True)

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        path = urlsplit(self.path).path.rstrip("/") or "/"

        if path == "/healthz":
            self._json(200, {"status": "ok", "scenario": self._scenario()})
            return
        if path == "/mock/state":
            self._json(200, self._state_payload())
            return
        if path == "/mock/reset" and method == "POST":
            self.server.state.reset()
            self._json(200, {"status": "reset"})
            return
        if path == "/mock/scenario" and method == "POST":
            body = self._read_json()
            scenario = str(body.get("scenario", ""))
            if scenario not in SCENARIOS:
                self._json(400, {"error": "unknown_scenario", "allowed": sorted(SCENARIOS)})
                return
            with self.server.state.lock:
                self.server.state.scenario = scenario
            self._json(200, {"scenario": scenario})
            return

        scenario = self._apply_fault()
        if scenario is None:
            return

        if method == "GET" and path == "/poster/api/v1/menu":
            self._menu("poster")
            return
        if method == "POST" and path == "/poster/api/v1/orders":
            self._create_order("poster")
            return
        if method == "GET" and path.startswith("/poster/api/v1/orders/"):
            self._order_status(path.rsplit("/", 1)[-1])
            return
        if method == "GET" and path == "/poster/api/v1/stop-list":
            self._json(200, self._stop_list("poster"))
            return

        if method == "GET" and path == "/iiko/api/1/nomenclature":
            self._menu("iiko")
            return
        if method == "POST" and path == "/iiko/api/1/auth":
            self._json(200, {"token": "mock-iiko-token"})
            return
        if method == "POST" and path == "/iiko/api/1/order/create":
            self._create_order("iiko")
            return
        if method == "GET" and path.startswith("/iiko/api/1/order/status/"):
            self._order_status(path.rsplit("/", 1)[-1])
            return
        if method == "GET" and path == "/iiko/api/1/stop-lists":
            self._json(200, self._stop_list("iiko"))
            return

        self._json(404, {"error": "not_found", "path": path})

    def _scenario(self) -> str:
        query = parse_qs(urlsplit(self.path).query)
        if "scenario" in query:
            return query["scenario"][0]
        header = self.headers.get("X-Mock-Scenario")
        if header:
            return header
        with self.server.state.lock:
            return self.server.state.scenario

    def _apply_fault(self) -> str | None:
        scenario = self._scenario()
        if scenario == "500":
            self._json(500, {"error": "mock_500"})
            return None
        if scenario == "timeout":
            time.sleep(self.server.timeout_seconds)
        return scenario

    def _menu(self, provider: str) -> None:
        scenario = self._scenario()
        if scenario == "empty":
            if provider == "poster":
                self._json(200, {"categories": [], "items": []})
            else:
                self._json(200, {"groups": [], "products": []})
            return

        if provider == "poster":
            menu = self.server.fixture("poster_menu")
        else:
            menu = self.server.fixture("iiko_menu")

        if scenario == "stop_list":
            stop_list = self._stop_list(provider)
            stop_ids = {
                str(item.get("pos_id"))
                for item in stop_list.get("items", stop_list.get("stopList", []))
                if item.get("is_stop_list", True)
            }
            for item in menu.get("items", []):
                item["is_stop_list"] = str(item.get("pos_id")) in stop_ids
            for product in menu.get("products", []):
                product["is_stop_list"] = str(product.get("id")) in stop_ids

        self._json(200, menu)

    def _stop_list(self, provider: str) -> dict[str, Any]:
        if provider == "poster":
            return dict(self.server.fixture("poster_stop_list"))
        return dict(self.server.fixture("iiko_stop_list"))

    def _create_order(self, provider: str) -> None:
        body = self._read_json()
        client_order_id = body.get("client_order_id")
        if not client_order_id and isinstance(body.get("order"), dict):
            client_order_id = body["order"].get("client_order_id")
        if not client_order_id:
            self._json(400, {"error": "client_order_id_required"})
            return

        if self._scenario() == "duplicate":
            self._json(
                200,
                {
                    "pos_order_id": f"{provider}-duplicate",
                    "status": "accepted",
                    "duplicate": True,
                },
            )
            return

        with self.server.state.lock:
            existing = self.server.state.orders.get(str(client_order_id))
            if existing is not None:
                result = {**existing, "duplicate": True}
            else:
                self.server.state.counter += 1
                result = {
                    "pos_order_id": f"{provider}-{self.server.state.counter}",
                    "status": "accepted",
                    "duplicate": False,
                }
                self.server.state.orders[str(client_order_id)] = result
                self.server.state.by_pos_id[result["pos_order_id"]] = result

        self._json(200, result)

    def _order_status(self, pos_order_id: str) -> None:
        with self.server.state.lock:
            result = self.server.state.by_pos_id.get(pos_order_id)
        if result is None:
            self._json(404, {"error": "order_not_found", "pos_order_id": pos_order_id})
            return
        self._json(
            200,
            {
                "pos_order_id": pos_order_id,
                "status": result["status"],
                "duplicate": result["duplicate"],
            },
        )

    def _state_payload(self) -> dict[str, Any]:
        with self.server.state.lock:
            return {
                "scenario": self.server.state.scenario,
                "orders_count": len(self.server.state.orders),
                "orders": list(self.server.state.orders.values()),
            }

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Клиент ушёл по таймауту (сценарий timeout) — это ожидаемо.
            pass


def build_server(
    host: str,
    port: int,
    fixtures_dir: Path,
    timeout_seconds: float,
) -> MockPosServer:
    return MockPosServer((host, port), fixtures_dir=fixtures_dir, timeout_seconds=timeout_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="menio mock POS")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--timeout-seconds", type=float, default=10.0)
    parser.add_argument(
        "--fixtures",
        type=Path,
        default=Path(__file__).resolve().parent / "fixtures",
    )
    args = parser.parse_args()

    server = build_server(args.host, args.port, args.fixtures, args.timeout_seconds)
    print(f"mock-pos listening on {args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
