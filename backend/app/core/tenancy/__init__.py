"""Контекст тенанта: токен -> TenantContext -> транзакция с SET LOCAL.

Правила, которые держит этот пакет:
- ``tenant_id`` приходит только из проверенного токена, не из тела/query/url;
- контекст живёт в транзакции (``set_config(..., is_local => true)``), поэтому
  не утекает в следующий запрос через пул соединений;
- эндпоинт без токена получает 401 до первого SQL.
"""

from app.core.tenancy.context import TenantContext, set_tenant_context, tenant_transaction
from app.core.tenancy.dependencies import get_tenant_connection, require_tenant_context
from app.core.tenancy.token import (
    InvalidTenantToken,
    TenantAuthNotConfigured,
    TenantTokenCodec,
    get_tenant_token_codec,
)

__all__ = [
    "InvalidTenantToken",
    "TenantAuthNotConfigured",
    "TenantContext",
    "TenantTokenCodec",
    "get_tenant_connection",
    "get_tenant_token_codec",
    "require_tenant_context",
    "set_tenant_context",
    "tenant_transaction",
]
