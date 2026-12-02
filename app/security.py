"""Password hashing (bcrypt) and JWT create/decode helpers (spec §2, R1, R2)."""
import base64
import hashlib
import time

import bcrypt
import jwt

from app.config import Settings
from app.errors import ApiError

# Fixed in code, not Settings/env: a production knob could be misconfigured to weak hashing. Tests patch it.
BCRYPT_ROUNDS = 12


def _prehash(password: str) -> bytes:
    # spec §2: bcrypt; SHA-256 pre-hash so >72-byte passwords work (Review Focus 1)
    return base64.b64encode(hashlib.sha256(password.encode()).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), hashed.encode())
    except ValueError:  # malformed stored hash
        return False


def create_token(user_id: int, settings: Settings, now: float | None = None) -> str:
    now = time.time() if now is None else now
    # R2: HS256, sub = user id, exp = iat + ttl (3600s default)
    payload = {"sub": str(user_id), "iat": int(now), "exp": int(now) + settings.jwt_ttl_seconds}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def unauthorized() -> ApiError:
    return ApiError(401, "unauthorized", "missing or invalid token", headers={"WWW-Authenticate": "Bearer"})


def decode_token(token: str, settings: Settings) -> int:
    # every failure mode maps to the same 401 (spec §4); algorithms pinned to block alg=none
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        return int(claims["sub"])
    except (jwt.PyJWTError, ValueError, TypeError):
        raise unauthorized() from None
