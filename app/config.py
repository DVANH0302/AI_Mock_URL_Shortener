import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    jwt_secret: str
    base_url: str = "http://localhost:8000"
    db_path: str = "app.db"
    jwt_ttl_seconds: int = 3600
    rate_auth_per_min: int = 10
    rate_redirect_per_min: int = 600
    rate_user_per_min: int = 60


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    secret = env.get("JWT_SECRET", "")
    if not secret:
        raise RuntimeError("JWT_SECRET is required")
    d = Settings(jwt_secret=secret)
    return Settings(
        jwt_secret=secret,
        base_url=env.get("BASE_URL", d.base_url),
        db_path=env.get("DB_PATH", d.db_path),
        jwt_ttl_seconds=int(env.get("JWT_TTL_SECONDS", d.jwt_ttl_seconds)),
        rate_auth_per_min=int(env.get("RATE_AUTH_PER_MIN", d.rate_auth_per_min)),
        rate_redirect_per_min=int(env.get("RATE_REDIRECT_PER_MIN", d.rate_redirect_per_min)),
        rate_user_per_min=int(env.get("RATE_USER_PER_MIN", d.rate_user_per_min)),
    )
