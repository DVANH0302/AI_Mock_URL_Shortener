"""create_app: builds the FastAPI app, wires settings, clock, DB and error handlers."""
import time
from collections.abc import Callable

from fastapi import Depends, FastAPI

from app.config import Settings, load_settings
from app import auth, links
from app.db import init_db
from app.errors import install_error_handlers
from app.ratelimit import FixedWindowLimiter, limit_by_ip


def create_app(settings: Settings | None = None, clock: Callable[[], float] = time.time) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="URL Shortener")
    app.state.settings = settings
    app.state.clock = clock  # injectable so tests can control time (JWT expiry, rate windows)
    app.state.limiter = FixedWindowLimiter(clock)
    init_db(settings.db_path)
    install_error_handlers(app)
    # R8: register + login share one per-IP bucket (applied here: ratelimit imports auth)
    app.include_router(auth.router, dependencies=[Depends(limit_by_ip("auth", "rate_auth_per_min"))])
    app.include_router(links.router)
    app.include_router(links.redirect_router)  # must be included last (catch-all /{code})
    return app
