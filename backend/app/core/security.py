"""Password hashing and JWT encode/decode utilities.

Uses the `bcrypt` library directly rather than passlib: passlib 1.7.x's
bcrypt backend detection is broken against bcrypt>=4.1 (it relies on a
`bcrypt.__about__` attribute that was removed upstream), and passlib has
been unmaintained for years with no fix forthcoming. Calling bcrypt directly
avoids that fragile interop layer entirely.
"""
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings

# bcrypt only uses the first 72 bytes of the input — enforced at the schema
# layer too (AdminRegisterRequest.password max_length=72) so this never
# silently truncates a longer password instead of hashing all of it.
_BCRYPT_MAX_BYTES = 72


def hash_password(plain_password: str) -> str:
    password_bytes = plain_password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    password_bytes = plain_password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))


def create_access_token(
    subject: str,
    role: str,
    expires_minutes: int | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """`role` distinguishes token audiences ("admin" vs "team") so a token
    minted for one can never be replayed against a dependency guarding the
    other, even though both are signed with the same secret."""
    minutes = expires_minutes if expires_minutes is not None else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    expire = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    payload: dict[str, Any] = {"sub": subject, "exp": expire, "type": "access", "role": role}
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Raises jwt.PyJWTError on invalid/expired token — callers translate to HTTP 401."""
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
