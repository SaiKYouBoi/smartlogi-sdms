import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.modules.auth.roles import Role
from app.modules.auth.schemas import CurrentUser


password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return password_hash.verify(password, stored_hash)
    except (UnknownHashError, HashVerificationError):
        return False


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(32))


@dataclass(frozen=True)
class TokenClaims:
    user_id: int
    role: Role


def create_access_token(user: CurrentUser) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user.id), "role": user.role.value,
            "iat": now,
            "exp": now + timedelta(
                minutes=settings.jwt_access_token_expire_minutes
            ),
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> TokenClaims:
    try:
        data = jwt.decode(
            token, settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "exp"]},
        )
        subject = data["sub"]
        if (
            not isinstance(subject, str) or not subject.isascii()
            or not subject.isdecimal() or len(subject) > 19
            or not 0 < int(subject) <= 9223372036854775807
            or type(data["exp"]) is not int
        ):
            raise AuthenticationError()
        return TokenClaims(user_id=int(subject), role=Role(data["role"]))
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError, OverflowError):
        raise AuthenticationError() from None