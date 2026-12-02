import pytest

from app.config import load_settings
from app.db import connect, init_db


def test_docs_loads(client):
    assert client.get("/docs").status_code == 200


def test_unknown_path_uses_error_format(client):
    r = client.get("/no/such/path")
    assert r.status_code == 404
    assert r.json() == {"error": {"code": "not_found", "message": r.json()["error"]["message"]}}


def test_load_settings_requires_jwt_secret():
    with pytest.raises(RuntimeError):
        load_settings({})
    with pytest.raises(RuntimeError):
        load_settings({"JWT_SECRET": ""})


def test_load_settings_reads_env():
    s = load_settings({"JWT_SECRET": "x", "BASE_URL": "http://s.ly", "RATE_USER_PER_MIN": "5"})
    assert (s.base_url, s.rate_user_per_min, s.db_path) == ("http://s.ly", 5, "app.db")


def test_init_db_creates_tables(settings):
    init_db(settings.db_path)
    names = {r[0] for r in connect(settings.db_path).execute("select name from sqlite_master where type='table'")}
    assert {"users", "urls"} <= names
