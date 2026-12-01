from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher
from pwdlib.hashers.bcrypt import BcryptHasher

from app.core.config import settings

# New passwords use Argon2; existing bcrypt hashes remain verifiable.
pwd_context = PasswordHash((Argon2Hasher(), BcryptHasher()))
ALGORITHM = 'HS256'


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    lifetime = expires_delta if expires_delta is not None else timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return jwt.encode(
        {'exp': datetime.now(timezone.utc) + lifetime, 'sub': str(subject)},
        settings.SECRET_KEY.get_secret_value(),
        algorithm=ALGORITHM,
    )


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (ValueError, UnknownHashError):
        return False


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)
