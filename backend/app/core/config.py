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


@lru_cache
def get_settings() -> Settings:
    return Settings()
