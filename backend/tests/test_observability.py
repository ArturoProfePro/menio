"""F-02: метрики, алерты и контекст структурных логов."""

from __future__ import annotations

import json
import logging

from app.core.logging import JsonFormatter
from app.core.observability import (
    RequestMetrics,
    alert_if_needed,
    bind_request_context,
    current_context,
)


class FakeNotifier:
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def alert(self, message: str) -> None:
        self.messages.append(message)


def test_metrics_track_5xx_and_slow() -> None:
    metrics = RequestMetrics()
    metrics.record(200, 10)
    metrics.record(500, 1200)
    metrics.record(503, 50)

    snapshot = metrics.snapshot()
    assert snapshot.requests == 3
    assert snapshot.errors_5xx == 2
    assert snapshot.slow_requests == 1


async def test_alert_on_health_failure() -> None:
    notifier = FakeNotifier()
    assert await alert_if_needed(RequestMetrics(), notifier, health_ok=False) is True
    assert "health" in notifier.messages[0]


async def test_alert_on_5xx_over_1_percent() -> None:
    metrics = RequestMetrics()
    for _ in range(100):
        metrics.record(200, 10)
    metrics.record(500, 10)
    metrics.record(500, 10)

    notifier = FakeNotifier()
    assert await alert_if_needed(metrics, notifier) is True
    assert "5xx rate" in notifier.messages[0]


async def test_no_alert_below_threshold() -> None:
    metrics = RequestMetrics()
    for _ in range(200):
        metrics.record(200, 10)

    notifier = FakeNotifier()
    assert await alert_if_needed(metrics, notifier) is False
    assert notifier.messages == []


def test_request_context_is_bound_and_reset() -> None:
    with bind_request_context(request_id="req-1", tenant_id="tenant-1"):
        assert current_context() == {"request_id": "req-1", "tenant_id": "tenant-1"}
    assert current_context() == {}


def test_json_log_has_request_and_tenant_fields() -> None:
    record = logging.LogRecord("menio.test", logging.INFO, __file__, 1, "ok", (), None)
    record.request_id = "req-1"
    record.tenant_id = "tenant-1"

    payload = json.loads(JsonFormatter().format(record))
    assert payload["request_id"] == "req-1"
    assert payload["tenant_id"] == "tenant-1"
