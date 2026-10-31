#!/usr/bin/env python3
"""Проверка прода: живость, задержки, сквозной заказ.

Запуск с машины, у которой есть доступ:

    uv run --project backend python loadtest/prod_check.py --base https://menio.kz
    uv run --project backend python loadtest/prod_check.py --base https://menio.kz --order
    uv run --project backend python loadtest/prod_check.py --base https://menio.kz --burst 50

Ничего не пишет в БД, кроме одного тестового заказа при `--order`
(`client_order_id` с префиксом `prodcheck-`, чтобы его было легко найти).
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
import uuid

import httpx

PASS = "\033[32mOK\033[0m"
WARN = "\033[33mWARN\033[0m"
FAIL = "\033[31mFAIL\033[0m"


def verdict(ok: bool, warn: bool = False) -> str:
    return PASS if ok else (WARN if warn else FAIL)


async def _latency(client: httpx.AsyncClient, url: str, samples: int) -> list[float]:
    out: list[float] = []
    for _ in range(samples):
        started = time.perf_counter()
        response = await client.get(url)
        out.append(time.perf_counter() - started)
        if response.status_code != 200:
            raise RuntimeError(f"{url} -> {response.status_code}")
    return out


async def _burst(client: httpx.AsyncClient, url: str, parallel: int, rounds: int) -> list[float]:
    out: list[float] = []

    async def hit() -> None:
        started = time.perf_counter()
        response = await client.get(url)
        out.append(time.perf_counter() - started)
        if response.status_code != 200:
            raise RuntimeError(f"{url} -> {response.status_code}")

    for _ in range(rounds):
        await asyncio.gather(*(hit() for _ in range(parallel)))
    return out


def pct(lat: list[float], p: float) -> float:
    lat = sorted(lat)
    return round(lat[min(len(lat) - 1, int(len(lat) * p))] * 1000, 1)


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, help="https://домен")
    parser.add_argument("--slug", default="aurum")
    parser.add_argument("--samples", type=int, default=100)
    parser.add_argument("--burst", type=int, default=20, help="параллельных запросов в пике")
    parser.add_argument("--order", action="store_true", help="создать тестовый заказ")
    args = parser.parse_args()

    base = args.base.rstrip("/")
    failures = 0

    async with httpx.AsyncClient(timeout=20.0, headers={"user-agent": "menio-prod-check"}) as client:
        print(f"\n{base}")
        print("-" * 62)

        # 1. Живость
        for path in ("/healthz", "/readyz"):
            try:
                started = time.perf_counter()
                response = await client.get(f"{base}{path}")
                elapsed = round((time.perf_counter() - started) * 1000, 1)
                ok = response.status_code == 200
                body = response.json() if ok else {}
                extra = f"checks={body.get('checks')}" if path == "/readyz" else ""
                print(f"{verdict(ok)}  {path:<28} {response.status_code}  {elapsed:>7} ms  {extra}")
                failures += 0 if ok else 1
            except Exception as exc:  # noqa: BLE001
                print(f"{FAIL}  {path:<28} {type(exc).__name__}: {exc}")
                failures += 1

        # 2. Публичные данные
        try:
            tenant = (await client.get(f"{base}/api/v1/public/tenants/{args.slug}")).json()
            venue = tenant["venue"]["id"]
            menu = (await client.get(f"{base}/api/v1/public/tenants/{args.slug}/menu")).json()
            items = menu["items"]
            ok = bool(items) and bool(venue)
            print(f"{verdict(ok)}  /public/tenants/{args.slug:<13} {len(items):>3} позиций, валюта {items[0]['currency'] if items else '—'}")
            failures += 0 if ok else 1
        except Exception as exc:  # noqa: BLE001
            print(f"{FAIL}  публичный каталог: {type(exc).__name__}: {exc}")
            return 1

        # 3. Задержки меню
        url = f"{base}/api/v1/public/tenants/{args.slug}/menu"
        try:
            lat = await _latency(client, url, args.samples)
            p50, p95, p99 = pct(lat, 0.50), pct(lat, 0.95), pct(lat, 0.99)
            ok = p95 < 300
            print(f"{verdict(ok, warn=p95 < 800)}  меню ×{args.samples:<3} p50={p50} ms  p95={p95} ms  p99={p99} ms")
            failures += 0 if ok else 1
        except Exception as exc:  # noqa: BLE001
            print(f"{FAIL}  меню: {type(exc).__name__}: {exc}")
            return 1

        # 4. Пик
        try:
            burst = await _burst(client, url, args.burst, rounds=3)
            ok = pct(burst, 0.95) < 800
            print(
                f"{verdict(ok, warn=pct(burst, 0.95) < 2000)}  пик ×{args.burst:<3} "
                f"p50={pct(burst, 0.50)} ms  p95={pct(burst, 0.95)} ms  "
                f"средн={round(statistics.fmean(burst) * 1000)} ms"
            )
            failures += 0 if ok else 1
        except Exception as exc:  # noqa: BLE001
            print(f"{FAIL}  пик: {type(exc).__name__}: {exc}")
            failures += 1

        # 5. Сквозной заказ
        if args.order and items:
            payload = {
                "tenant_slug": args.slug,
                "venue_id": venue,
                "client_order_id": f"prodcheck-{uuid.uuid4().hex}",
                "table_label": "0",
                "cart": {"lines": [{"pos_id": items[0]["pos_id"], "quantity": 1}]},
            }
            try:
                started = time.perf_counter()
                response = await client.post(f"{base}/api/v1/public/orders", json=payload)
                elapsed = round((time.perf_counter() - started) * 1000, 1)
                body = response.json()
                ok = response.status_code == 200
                status = body.get("status", "—")
                print(f"{verdict(ok)}  заказ {status:<16} {elapsed:>7} ms  total={body.get('total', '—')}")
                failures += 0 if ok else 1
            except Exception as exc:  # noqa: BLE001
                print(f"{FAIL}  заказ: {type(exc).__name__}: {exc}")
                failures += 1

    print("-" * 62)
    if failures == 0:
        print(f"{PASS} прод отвечает штатно\n")
        return 0
    print(f"{FAIL} проблем: {failures}\n")
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
