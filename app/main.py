"""ASGI entry point: `uvicorn app.main:app` (requires JWT_SECRET in env)."""
from app.config import load_settings
from app.factory import create_app

app = create_app(load_settings())
