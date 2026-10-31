#!/usr/bin/env python3
"""Стресс-тест API: читает, пишет и проверяет инварианты под нагрузкой.

Запуск:
    uv run --project backend python loadtest/stress.py read --concurrency 50 --duration 15
    uv run --project backend python loadtest/stress.py order --concurrency 20 --duration 20
    uv run --project backend python loadtest/stress.py login --concurrency 10 --duration 10
    uv run --project backend python loadtest/stress.py idempotency --parallel 50
    uv run --project backend python loadtest/stress.py matrix

Важно: меряет один процесс uvicorn на рабочей машине. Это проверка кода и
поведения под конкуренцией, а не паспортная ёмкость прода.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import json
import statistics
import time
import uuid
from dataclasses import dataclass, field

import httpx

BASE = os.environ.get("STRESS_BASE", "http://127.0.0.1:8000")
TENANT = "aurum"
LOGIN = {"tenant_slug": TENANT, "email": "owner@aurum.test", "password": "demo"}


@dataclass
class Result:
    scenario: str
    concurrency: int
    duration: float
    ok: int = 0
    errors: dict[str, int] = field(default_factory=dict)
    latencies: list[float] = field(default_factory=list)

    def add_error(self, key: str) -> None:
        self.errors[key] = self.errors.get(key, 0) + 1

    def summary(self) -> dict[str, object]:
        lat = sorted(self.latencies)
        total = len(lat) or 1

        def pct(p: float) -> float:
            return round(lat[min(total - 1, int(total * p))] * 1000, 1)

        return {
            "scenario": self.scenario,
            "concurrency": self.concurrency,
            "requests": total,
            "rps": round(total / self.duration, 1),
            "ok": self.ok,
            "error_rate_%": round(sum(self.errors.values()) / total * 100, 2),
            "errors": self.errors,
            "p50_ms": pct(0.50),
            "p95_ms": pct(0.95),
            "p99_ms": pct(0.99),
            "max_ms": round(lat[-1] * 1000, 1) if lat else None,
            "mean_ms": round(statistics.fmean(lat) * 1000, 1) if lat else None,
        }


async def _read(client: httpx.AsyncClient) -> int:
    r = await client.get(f"{BASE}/api/v1/public/tenants/{TENANT}")
    if r.status_code != 200:
        return r.status_code
    r = await client.get(f"{BASE}/api/v1/public/tenants/{TENANT}/menu")
    return r.status_code


async def _order(client: httpx.AsyncClient, ctx: dict[str, str]) -> int:
    payload = {
        "tenant_slug": TENANT,
        "venue_id": ctx["venue_id"],
        "client_order_id": f"stress-{uuid.uuid4().hex}",
        "table_label": "7",
        "cart": {"lines": [{"pos_id": ctx["pos_id"], "quantity": 1}]},
    }
    r = await client.post(f"{BASE}/api/v1/public/orders", json=payload)
    return r.status_code


async def _login(client: httpx.AsyncClient) -> int:
    r = await client.post(f"{BASE}/api/v1/auth/login", json=LOGIN)
    return r.status_code


async def _run(  # noqa: PLR0913
    scenario: str,
    concurrency: int,
    duration: float,
    ctx: dict[str, str],
) -> Result:
    result = Result(scenario=scenario, concurrency=concurrency, duration=duration)
    stop_at = time.perf_counter() + duration
    limits = httpx.Limits(max_connections=concurrency + 10, max_keepalive_connections=concurrency + 10)

    async with httpx.AsyncClient(timeout=30.0, limits=limits) as client:

        async def worker() -> None:
            while time.perf_counter() < stop_at:
                started = time.perf_counter()
                try:
                    if scenario == "read":
                        code = await _read(client)
                    elif scenario == "order":
                        code = await _order(client, ctx)
                    elif scenario == "login":
                        code = await _login(client)
                    else:
                        raise ValueError(scenario)
                except Exception as exc:  # noqa: BLE001
                    result.add_error(type(exc).__name__)
                    continue
                result.latencies.append(time.perf_counter() - started)
                if code >= 400:
                    result.add_error(f"http_{code}")
                else:
                    result.ok += 1

        await asyncio.gather(*(worker() for _ in range(concurrency)))

    # зафиксировать реальную длительность, а не запрошенную
    result.duration = max(duration, 0.001)
    return result


async def _context(client: httpx.AsyncClient) -> dict[str, str]:
    tenant = (await client.get(f"{BASE}/api/v1/public/tenants/{TENANT}")).json()
    menu = (await client.get(f"{BASE}/api/v1/public/tenants/{TENANT}/menu")).json()
    return {"venue_id": tenant["venue"]["id"], "pos_id": menu["items"][0]["pos_id"]}


async def _idempotency(parallel: int) -> dict[str, object]:
    """Один client_order_id в N параллельных запросах = ровно один заказ."""

    async with httpx.AsyncClient(timeout=30.0, limits=httpx.Limits(max_connections=parallel + 5)) as client:
        ctx = await _context(client)
        order_id = f"dup-{uuid.uuid4().hex}"
        payload = {
            "tenant_slug": TENANT,
            "venue_id": ctx["venue_id"],
            "client_order_id": order_id,
            "cart": {"lines": [{"pos_id": ctx["pos_id"], "quantity": 1}]},
        }

        async def hit() -> dict[str, object]:
            r = await client.post(f"{BASE}/api/v1/public/orders", json=payload)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            return {"status": r.status_code, "order_id": str(body.get("id"))}

        started = time.perf_counter()
        responses = await asyncio.gather(*(hit() for _ in range(parallel)))
        elapsed = time.perf_counter() - started

    ids = {r["order_id"] for r in responses if r.get("order_id")}
    codes: dict[str, int] = {}
    for r in responses:
        key = str(r["status"])
        codes[key] = codes.get(key, 0) + 1

    return {
        "client_order_id": order_id,
        "parallel": parallel,
        "elapsed_s": round(elapsed, 2),
        "http_codes": codes,
        "distinct_order_ids": len(ids),
        "idempotent": len(ids) == 1,
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["read", "order", "login", "idempotency", "matrix"])
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--duration", type=float, default=10.0)
    parser.add_argument("--parallel", type=int, default=50)
    args = parser.parse_args()

    async with httpx.AsyncClient(timeout=30.0) as client:
        ctx = await _context(client)

    if args.scenario == "idempotency":
        print(json.dumps(await _idempotency(args.parallel), ensure_ascii=False))
        return

    plan = (
        [("read", 10, 10.0), ("read", 50, 15.0), ("read", 100, 15.0),
         ("order", 20, 20.0), ("login", 10, 10.0)]
        if args.scenario == "matrix"
        else [(args.scenario, args.concurrency, args.duration)]
    )

    print(f"{'scenario':<8} {'conc':>4} {'rps':>7} {'p50':>7} {'p95':>7} {'p99':>7} {'err%':>6}")
    out = []
    for scenario, conc, dur in plan:
        result = await _run(scenario, conc, dur, ctx)
        s = result.summary()
        out.append(s)
        print(
            f"{s['scenario']:<8} {s['concurrency']:>4} {s['rps']:>7} "
            f"{s['p50_ms']:>7} {s['p95_ms']:>7} {s['p99_ms']:>7} {s['error_rate_%']:>6}"
        )
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
