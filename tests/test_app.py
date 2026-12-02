import pytest

from app.config import load_settings
from app.db import connect, init_db


def test_docs_loads(client):
    """App boots and the OpenAPI docs page is served."""
    assert client.get("/docs").status_code == 200


def test_unknown_path_uses_error_format(client):
    """Unknown path returns 404 in spec §2 error format with code not_found."""
    r = client.get("/no/such/path")
    assert r.status_code == 404
    assert r.json() == {"error": {"code": "not_found", "message": r.json()["error"]["message"]}}


def test_load_settings_requires_jwt_secret():
    """Missing or empty JWT_SECRET is a startup error (spec §2)."""
    with pytest.raises(RuntimeError):
        load_settings({})
    with pytest.raises(RuntimeError):
        load_settings({"JWT_SECRET": ""})


def test_load_settings_reads_env():
    """Env vars override defaults and ints are parsed; unset DB_PATH keeps default."""
    s = load_settings({"JWT_SECRET": "x", "BASE_URL": "http://s.ly", "RATE_USER_PER_MIN": "5"})
    assert (s.base_url, s.rate_user_per_min, s.db_path) == ("http://s.ly", 5, "app.db")


def test_init_db_creates_tables(settings):
    """init_db creates the users and urls tables."""
    init_db(settings.db_path)
    conn = connect(settings.db_path)
    try:
        names = {r[0] for r in conn.execute("select name from sqlite_master where type='table'")}
    finally:
        conn.close()
    assert {"users", "urls"} <= names
