"""Настройки контекста тенанта (отдельно от общих, чтобы не расширять scope A-05)."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class TenancySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MENIO_", env_file=".env", extra="ignore")

    tenant_token_secret: SecretStr = SecretStr("")
    tenant_token_ttl_seconds: int = 3600
    secret_key: SecretStr = SecretStr("")


@lru_cache
def get_tenancy_settings() -> TenancySettings:
    return TenancySettings()
