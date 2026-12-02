"""Settings dataclass and env-var loading (spec §2 Config)."""
import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    jwt_secret: str  # spec §2: JWT_SECRET, required (no default)
    base_url: str = "http://localhost:8000"  # spec §2 default
    db_path: str = "app.db"  # spec §2 default
    jwt_ttl_seconds: int = 3600  # spec §2: token expires in 1 hour
    # spec §4 rate limits (per minute): auth 10/IP, redirect 600/IP, other 60/user
    rate_auth_per_min: int = 10
    rate_redirect_per_min: int = 600
    rate_user_per_min: int = 60


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    secret = env.get("JWT_SECRET", "")
    # spec §2 config: JWT_SECRET required; missing or empty fails fast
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
