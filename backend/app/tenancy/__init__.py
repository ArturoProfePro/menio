"""Staff-аутентификация: пароли, токены, роли и точки доступа.

HTTP-роуты живут в `app.api.auth`; домен про этот пакет не знает — сюда ходят
только зависимости FastAPI, чтобы получить проверенный `StaffPrincipal`.
"""

from app.tenancy.passwords import hash_password, verify_password
from app.tenancy.tokens import StaffIdentity, StaffPrincipal, StaffTokenCodec

__all__ = [
    "StaffIdentity",
    "StaffPrincipal",
    "StaffTokenCodec",
    "hash_password",
    "verify_password",
]
