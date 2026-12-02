"""create_app: builds the FastAPI app, wires settings, clock, DB and error handlers."""
import time
from collections.abc import Callable

from fastapi import FastAPI

from app.config import Settings, load_settings
from app import auth
from app.db import init_db
from app.errors import install_error_handlers


def create_app(settings: Settings | None = None, clock: Callable[[], float] = time.time) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="URL Shortener")
    app.state.settings = settings
    app.state.clock = clock  # injectable so tests can control time (JWT expiry, rate windows)
    init_db(settings.db_path)
    install_error_handlers(app)
    app.include_router(auth.router)
    # Routers (links, redirect) are included here by later tasks.
    return app
