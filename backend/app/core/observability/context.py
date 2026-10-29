"""Контекст логов: request_id + tenant_id на время запроса."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_context: ContextVar[dict[str, str] | None] = ContextVar("menio_log_context", default=None)


@contextmanager
def bind_request_context(*, request_id: str, tenant_id: str | None = None) -> Iterator[None]:
    value = {"request_id": request_id}
    if tenant_id:
        value["tenant_id"] = tenant_id
    token = _context.set(value)
    try:
        yield
    finally:
        _context.reset(token)


def current_context() -> dict[str, str]:
    return dict(_context.get() or {})
