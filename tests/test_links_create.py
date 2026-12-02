"""Create-link, redirect and auth-guard tests (spec R3, R4; T11-T25, RF2, RF4)."""
import time

import jwt
import pytest

from app.codes import is_valid_code
from app.security import create_token, decode_token
from tests.conftest import signup


def create(client, headers, url="https://example.com"):
    return client.post("/urls", json={"long_url": url}, headers=headers)


def test_create_requires_token(client):
    """T11: no token -> 401 unauthorized with WWW-Authenticate: Bearer."""
    r = client.post("/urls", json={"long_url": "https://example.com"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"
    assert r.headers["WWW-Authenticate"] == "Bearer"


def test_tampered_token(client):
    """T12: token with a modified middle signature char -> 401."""
    h = signup(client)
    tok = h["Authorization"]
    # flip a middle signature char: the last b64url char has unused bits, so flipping it can be a no-op
    head, payload, sig = tok.split(".")
    sig = sig[:10] + ("A" if sig[10] != "A" else "B") + sig[11:]
    bad = ".".join([head, payload, sig])
    assert create(client, {"Authorization": bad}).status_code == 401


def test_expired_token(client, settings):
    """T13: token issued over an hour ago -> 401."""
    h = signup(client)
    uid = decode_token(h["Authorization"].split(" ")[1], settings)
    tok = create_token(uid, settings, now=time.time() - 3601)
    assert create(client, {"Authorization": f"Bearer {tok}"}).status_code == 401


def test_bad_auth_headers(client, settings):
    """RF4: malformed scheme, empty token, unknown user, non-numeric sub -> 401."""
    signup(client)
    unknown_user = create_token(999, settings)
    bad_sub = jwt.encode({"sub": "abc", "exp": int(time.time()) + 600}, settings.jwt_secret, algorithm="HS256")
    for value in ["Basic abc", "Bearer", "Bearer ", f"Bearer {unknown_user}", f"Bearer {bad_sub}"]:
        r = create(client, {"Authorization": value})
        assert r.status_code == 401, value
        assert r.json()["error"]["code"] == "unauthorized"


def test_create_ok(client):
    """T14: valid create -> 201 with valid code, short_url and echoed long_url."""
    r = create(client, signup(client))
    assert r.status_code == 201
    body = r.json()
    assert is_valid_code(body["code"])
    assert body["short_url"] == "http://localhost:8000/" + body["code"]
    assert body["long_url"] == "https://example.com"


def test_same_url_twice_new_codes(client):
    """T15: same URL twice yields two different codes."""
    h = signup(client)
    a, b = create(client, h), create(client, h)
    assert a.status_code == b.status_code == 201
    assert a.json()["code"] != b.json()["code"]


def test_url_trimmed(client):
    """T16: surrounding whitespace is trimmed."""
    r = create(client, signup(client), "  https://example.com  ")
    assert r.json()["long_url"] == "https://example.com"


@pytest.mark.parametrize("body", [{}, {"long_url": ""}, {"long_url": 5}])
def test_missing_or_empty_url(client, body):
    """T17: missing / empty / non-string long_url -> 422 invalid_url."""
    r = client.post("/urls", json=body, headers=signup(client))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_url"


@pytest.mark.parametrize("url", ["javascript:alert(1)", "ftp://x.com"])
def test_bad_scheme(client, url):
    """T18: non-http(s) schemes -> 422 invalid_url."""
    r = create(client, signup(client), url)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_url"


def test_url_length_limit(client):
    """T19: 2048 chars accepted, 2049 rejected."""
    h = signup(client)
    prefix = "https://example.com/"
    assert create(client, h, prefix + "a" * (2048 - len(prefix))).status_code == 201
    r = create(client, h, prefix + "a" * (2049 - len(prefix)))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_url"


def test_self_url_rejected(client):
    """T20: URL pointing at our own base_url -> 422 invalid_url."""
    r = create(client, signup(client), "http://localhost:8000/abcdefg")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_url"


def test_collision_retries(client, monkeypatch):
    """T21: a code collision is retried and the next code is used."""
    codes = iter(["AAAAAAA", "AAAAAAA", "BBBBBBB"])
    monkeypatch.setattr("app.links.generate_code", lambda: next(codes))
    h = signup(client)
    assert create(client, h).json()["code"] == "AAAAAAA"
    r = create(client, h)
    assert r.status_code == 201
    assert r.json()["code"] == "BBBBBBB"


def test_collision_gives_up(client, monkeypatch):
    """T22: 5 consecutive collisions -> 500 code_generation_failed."""
    h = signup(client)
    monkeypatch.setattr("app.links.generate_code", lambda: "AAAAAAA")
    assert create(client, h).status_code == 201
    calls = []

    def always_taken():
        calls.append(1)
        return "AAAAAAA"

    monkeypatch.setattr("app.links.generate_code", always_taken)
    r = create(client, h)
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "code_generation_failed"
    assert len(calls) == 5


def test_redirect_ok(client):
    """T23: GET /{code} without auth -> 302 to the long URL."""
    code = create(client, signup(client)).json()["code"]
    r = client.get(f"/{code}")
    assert r.status_code == 302
    assert r.headers["Location"] == "https://example.com"


def test_redirect_unknown(client):
    """T24: unknown well-formed code -> 404 not_found."""
    r = client.get("/ZZZZZZZ")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("path", ["/abc", "/abcdefgh", "/abc-ef1"])
def test_redirect_malformed(client, path):
    """T25: malformed code -> 404."""
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("kwargs", [{"content": "[]"}, {"content": "hello"}, {"content": ""}])
def test_body_not_object(client, kwargs):
    """RF2: non-object or empty body -> 422 invalid_request."""
    headers = {**signup(client), "Content-Type": "application/json"}
    r = client.post("/urls", headers=headers, **kwargs)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"
