import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.api.admin import router as admin_router
from app.api.health import router as health_router
from app.api.public import router as public_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.middleware import RequestContextMiddleware
from app.ordering.api import router as orders_router
from app.ordering.events import OrderEventBus
from app.ordering.events_api import router as kitchen_router
from app.ordering.queue import RedisPosRetryQueue
from app.pos.poster import PosterAdapter
from app.tenancy.api import router as auth_router
from app.tenancy.api import venues_router

log = logging.getLogger("menio.app")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    setup_logging(settings.env)

    engine: AsyncEngine = create_async_engine(settings.database_url, pool_pre_ping=True)
    redis: Redis = Redis.from_url(settings.redis_url)

    app.state.engine = engine
    app.state.redis = redis
    app.state.order_event_bus = OrderEventBus()
    app.state.pos_retry_queue = RedisPosRetryQueue(redis)
    app.state.pos = (
        PosterAdapter(os.environ.get("MENIO_POS_BASE_URL", "http://localhost:8081"))
        if os.environ.get("MENIO_POS_PROVIDER", "poster") != "none"
        else None
    )
    log.info("startup", extra={"version": settings.version, "env": settings.env})

    try:
        yield
    finally:
        await redis.aclose()
        await engine.dispose()
        log.info("shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="menio",
        version=settings.version,
        lifespan=lifespan,
        docs_url="/docs" if settings.env != "prod" else None,
        redoc_url=None,
    )
    origins = [
        origin.strip()
        for origin in os.environ.get(
            "MENIO_CORS_ORIGINS",
            "http://localhost:3001,http://127.0.0.1:3001,http://localhost:3002,http://127.0.0.1:3002",
        ).split(",")
        if origin.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(venues_router)
    app.include_router(orders_router)
    app.include_router(kitchen_router)
    app.include_router(public_router)
    app.include_router(admin_router)
    return app


app = create_app()
