"""Rate limiting tests (spec R8, T42-T45)."""
import dataclasses

from fastapi.testclient import TestClient

from app.factory import create_app
from app.ratelimit import FixedWindowLimiter
from tests.conftest import FakeClock, signup


def test_allows_up_to_limit():
    """Unit: first `limit` hits pass, the next is rejected."""
    lim = FixedWindowLimiter(FakeClock())
    assert [lim.hit("k", 3) for _ in range(3)] == [None, None, None]
    assert lim.hit("k", 3) >= 1


def test_keys_independent():
    """Unit: one key being limited does not affect another."""
    lim = FixedWindowLimiter(FakeClock())
    for _ in range(4):
        lim.hit("a", 3)
    assert lim.hit("b", 3) is None


def test_retry_after_value():
    """Unit: 20s into the window -> Retry-After 40."""
    lim = FixedWindowLimiter(FakeClock(999_980.0))  # 999_980 % 60 == 20
    for _ in range(3):
        lim.hit("k", 3)
    assert lim.hit("k", 3) == 40


def test_login_rate_limited_by_ip(client):
    """T42: 11th auth call from one IP in a minute is 429 with Retry-After."""
    for _ in range(10):
        assert client.post("/auth/login", json={}).status_code != 429
    r = client.post("/auth/login", json={})
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"
    assert int(r.headers["Retry-After"]) >= 1


def test_user_rate_limited(client):
    """T43: 61st authenticated request in a minute is 429."""
    h = signup(client)
    for _ in range(60):
        assert client.get("/urls", headers=h).status_code == 200
    assert client.get("/urls", headers=h).status_code == 429


def test_other_user_not_affected(client):
    """T44: one user's limit does not throttle another user."""
    a = signup(client, email="a@x.com")
    b = signup(client, email="b@x.com")
    for _ in range(60):
        client.get("/urls", headers=a)
    assert client.get("/urls", headers=a).status_code == 429
    assert client.get("/urls", headers=b).status_code == 200


def test_limit_resets_after_window(client, clock):
    """T45: the limit resets once the window rolls over."""
    h = signup(client)
    for _ in range(61):
        client.get("/urls", headers=h)
    clock.advance(60)
    assert client.get("/urls", headers=h).status_code == 200


def test_redirect_rate_limited(settings, clock):
    """R8: redirects are limited per IP (configured to 3 here)."""
    app = create_app(dataclasses.replace(settings, rate_redirect_per_min=3), clock=clock)
    with TestClient(app, follow_redirects=False) as c:
        h = signup(c)
        code = c.post("/urls", json={"long_url": "https://example.com/x"}, headers=h).json()["code"]
        assert [c.get(f"/{code}").status_code for _ in range(3)] == [302, 302, 302]
        assert c.get(f"/{code}").status_code == 429
