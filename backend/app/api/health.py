"""Ops-эндпоинты: liveness и readiness.

/healthz — жив ли процесс (без внешних зависимостей).
/readyz  — можно ли принимать трафик (БД + Redis).
"""

import asyncio
import logging
from typing import TYPE_CHECKING

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings

if TYPE_CHECKING:
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import AsyncEngine

router = APIRouter(tags=["ops"])
log = logging.getLogger("menio.health")

TIMEOUT_SECONDS = 2.0


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "version": settings.version, "env": settings.env}


async def _check_db(engine: "AsyncEngine") -> str:
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            async with engine.connect() as conn:
                await conn.execute(text("select 1"))
        return "ok"
    except Exception as exc:  # зависимость недоступна — это не падение процесса
        log.warning("db check failed", extra={"error": type(exc).__name__})
        return "fail"


async def _check_redis(redis: "Redis") -> str:
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            await redis.ping()
        return "ok"
    except Exception as exc:
        log.warning("redis check failed", extra={"error": type(exc).__name__})
        return "fail"


@router.get("/readyz")
async def readyz(request: Request) -> JSONResponse:
    checks = {
        "db": await _check_db(request.app.state.engine),
        "redis": await _check_redis(request.app.state.redis),
    }
    ok = all(value == "ok" for value in checks.values())
    return JSONResponse(
        {"status": "ok" if ok else "degraded", "checks": checks},
        status_code=200 if ok else 503,
    )
