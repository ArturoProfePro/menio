"""Пароли стаффа: только Argon2id.

Приёмка A-06 прямо запрещает другие схемы. Поэтому проверка отклоняет хеши
``$argon2i$`` и ``$argon2d$`` ещё до вызова библиотеки, а ``hash_password``
всегда использует ``Type.ID``.
"""

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

ARGON2ID_PREFIX = "$argon2id$"

_hasher = PasswordHasher(type=Type.ID)


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("пустой пароль не хешируется")
    return _hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    if not encoded.startswith(ARGON2ID_PREFIX):
        return False
    try:
        return bool(_hasher.verify(encoded, password))
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False
