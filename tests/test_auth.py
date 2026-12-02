"""Register/login endpoint tests T01-T10 (+ Review Focus 1)."""
from concurrent.futures import ThreadPoolExecutor

from app.db import connect

CREDS = {"email": "a@x.com", "password": "password1"}


def _register(client, **over):
    return client.post("/auth/register", json={**CREDS, **over})


def test_register_ok(client):
    """T01: register returns 201 with email and never echoes the password."""
    r = _register(client)
    assert r.status_code == 201
    assert r.json()["email"] == "a@x.com"
    assert isinstance(r.json()["user_id"], int)
    assert "password" not in r.text


def test_register_duplicate(client):
    """T02: second register of same email is 409 email_taken."""
    _register(client)
    r = _register(client)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


def test_register_case_insensitive_duplicate(client):
    """T03: emails are case-insensitive for uniqueness."""
    assert _register(client, email="A@x.com").status_code == 201
    assert _register(client, email="a@x.com").status_code == 409


def test_register_bad_email(client):
    """T04: malformed email is 422 invalid_email."""
    r = _register(client, email="nope")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_email"


def test_register_weak_password(client):
    """T05: 7-char password is 422 weak_password."""
    r = _register(client, password="1234567")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "weak_password"


def test_register_concurrent_same_email(client):
    """T06: concurrent duplicate registers yield exactly one 201 and one 409."""
    with ThreadPoolExecutor(2) as ex:
        results = list(ex.map(lambda _: _register(client).status_code, range(2)))
    assert sorted(results) == [201, 409]


def test_password_stored_hashed(client, settings):
    """T07: DB holds a bcrypt hash, not the plain password."""
    _register(client)
    conn = connect(settings.db_path)
    try:
        h = conn.execute("SELECT password_hash FROM users").fetchone()["password_hash"]
    finally:
        conn.close()
    assert h != "password1"
    assert h.startswith("$2")


def test_login_ok(client):
    """T08: valid login returns bearer token with 3600s expiry."""
    _register(client)
    r = client.post("/auth/login", json=CREDS)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 3600
    assert body["access_token"]


def test_login_wrong_password(client):
    """T09: wrong password is 401 invalid_credentials."""
    _register(client)
    r = client.post("/auth/login", json={**CREDS, "password": "wrongpass1"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_credentials"


def test_login_unknown_email_same_body(client):
    """T10: unknown email and wrong password give identical 401 bodies."""
    _register(client)
    r1 = client.post("/auth/login", json={"email": "nobody@x.com", "password": "password1"})
    r2 = client.post("/auth/login", json={**CREDS, "password": "wrongpass1"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json() == r2.json()


def test_login_malformed_input_is_401_not_422(client):
    """Spec §4: login never returns 422; bad/missing fields are invalid_credentials."""
    for body in ({}, {"email": "nope", "password": "x"}, {"email": 5, "password": ["a"]}):
        r = client.post("/auth/login", json=body)
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "invalid_credentials"


def test_register_login_long_unicode_password(client):
    """Review Focus 1: >72-byte unicode password registers and logs in."""
    pw = "mậtkhẩu" * 20
    assert _register(client, password=pw).status_code == 201
    assert client.post("/auth/login", json={**CREDS, "password": pw}).status_code == 200


def test_login_ignores_current_password_policy(client, monkeypatch):
    """Password policy applies at register only; tightening it must not lock out existing users."""
    assert _register(client).status_code == 201
    monkeypatch.setattr("app.validation.MIN_PASSWORD_LEN", 12)
    r = _register(client, email="b@x.com")  # 9-char password now too weak
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "weak_password"
    assert client.post("/auth/login", json=CREDS).status_code == 200
