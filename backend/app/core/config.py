from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки из окружения с префиксом MENIO_.

    Секреты сюда не хардкодятся: значения приходят из env или secret store.
    """

    model_config = SettingsConfigDict(env_prefix="MENIO_", env_file=".env", extra="ignore")

    env: str = "dev"
    version: str = "0.1.0"
    database_url: str = "postgresql+asyncpg://menio:menio@localhost:5432/menio"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint: str = "http://localhost:9000"

    # POS: провайдер по умолчанию для dev и одного пилота. Рабочий путь —
    # подключение из pos_connection точки (см. app.pos.resolver).
    pos_provider: str = "poster"
    pos_base_url: str = "http://localhost:8081"

    # CORS: списком через запятую.
    cors_origins: str = (
        "http://localhost:3001,http://127.0.0.1:3001,http://localhost:3002,http://127.0.0.1:3002"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
