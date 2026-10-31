import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.api.admin import router as admin_router
from app.api.auth import auth_router, venues_router
from app.api.health import router as health_router
from app.api.kitchen import router as kitchen_router
from app.api.orders import router as orders_router
from app.api.public import router as public_router
from app.core.config import Settings, get_settings
from app.core.logging import setup_logging
from app.core.middleware import RequestContextMiddleware
from app.ordering.events import OrderEventBus
from app.ordering.queue import RedisPosRetryQueue
from app.pos.poster import PosterAdapter
from app.pos.resolver import DbPosResolver, PosResolver, StaticPosResolver
from app.tenancy.onboarding import OnboardingNotConfigured, get_secret_box

log = logging.getLogger("menio.app")


def build_pos_resolver(engine: AsyncEngine, settings: Settings) -> PosResolver:
    """POS по точке из БД; fallback — один адаптер из env для dev и пилота.

    В prod fallback выключен принудительно: иначе тенант без `pos_connection`
    молча уехал бы в чужой POS. Пилот с одной точкой работает в dev/staging.
    """

    fallback = (
        PosterAdapter(settings.pos_base_url)
        if settings.pos_provider != "none" and settings.env != "prod"
        else None
    )

    try:
        secret_box = get_secret_box()
    except OnboardingNotConfigured as exc:
        log.warning("pos resolver without secret box", extra={"error": type(exc).__name__})
        return StaticPosResolver(fallback)

    return DbPosResolver(engine, secret_box, fallback=fallback)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    setup_logging(settings.env)

    engine: AsyncEngine = create_async_engine(
        settings.database_url,
        # pre_ping — лишний roundtrip на каждый checkout; в проде его роль
        # закрывают pool_recycle и healthcheck самой БД.
        pool_pre_ping=False,
        pool_recycle=1800,
    )
    redis: Redis = Redis.from_url(settings.redis_url)

    app.state.engine = engine
    app.state.redis = redis
    app.state.order_event_bus = OrderEventBus()
    app.state.pos_retry_queue = RedisPosRetryQueue(redis)
    app.state.pos_resolver = build_pos_resolver(engine, settings)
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
    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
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
