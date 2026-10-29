"""Простые in-process метрики для алертов.

Не заменяют Prometheus, но дают детерминированный контракт: 5xx rate > 1%
или failed health → alert. Медленный запрос — > 1000 мс.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

SLOW_MS = 1000.0
ERROR_RATE_THRESHOLD = 0.01
MIN_REQUESTS = 100


class AlertNotifier(Protocol):
    async def alert(self, message: str) -> None: ...


@dataclass(frozen=True, slots=True)
class Snapshot:
    requests: int
    errors_5xx: int
    slow_requests: int

    @property
    def error_rate(self) -> float:
        return self.errors_5xx / self.requests if self.requests else 0.0


class RequestMetrics:
    def __init__(self) -> None:
        self._requests = 0
        self._errors = 0
        self._slow = 0

    def record(self, status_code: int, duration_ms: float) -> None:
        self._requests += 1
        if status_code >= 500:
            self._errors += 1
        if duration_ms > SLOW_MS:
            self._slow += 1

    def snapshot(self) -> Snapshot:
        return Snapshot(
            requests=self._requests,
            errors_5xx=self._errors,
            slow_requests=self._slow,
        )


async def alert_if_needed(
    metrics: RequestMetrics,
    notifier: AlertNotifier,
    *,
    health_ok: bool = True,
) -> bool:
    snapshot = metrics.snapshot()

    if not health_ok:
        await notifier.alert("menio health check failed")
        return True

    if snapshot.requests >= MIN_REQUESTS and snapshot.error_rate > ERROR_RATE_THRESHOLD:
        await notifier.alert(f"menio 5xx rate {snapshot.error_rate:.2%} over {snapshot.requests} requests")
        return True

    return False
