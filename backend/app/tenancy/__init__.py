"""Staff-аутентификация: пароли, токены, роли и точки доступа.

Домен не знает про этот пакет: сюда ходят только HTTP-роуты, чтобы получить
проверенный ``StaffPrincipal`` и соединение с контекстом тенанта.
"""

from app.tenancy.api import router as auth_router
from app.tenancy.api import venues_router
from app.tenancy.passwords import hash_password, verify_password
from app.tenancy.tokens import StaffIdentity, StaffPrincipal, StaffTokenCodec

__all__ = [
    "StaffIdentity",
    "StaffPrincipal",
    "StaffTokenCodec",
    "auth_router",
    "hash_password",
    "venues_router",
    "verify_password",
]
