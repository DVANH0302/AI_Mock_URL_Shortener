"""Shared fixtures: fake clock, temp-DB settings, test client, signup helper."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.factory import create_app


class FakeClock:
    """Manually advanced clock for deterministic time-based tests."""

    def __init__(self, start: float = 1_000_000.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture(autouse=True)
def fast_bcrypt(monkeypatch):
    # test-only: cost 4 is bcrypt's minimum, keeps the suite fast; production stays at 12
    monkeypatch.setattr("app.security.BCRYPT_ROUNDS", 4)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def settings(tmp_path):
    return Settings(jwt_secret="test-secret-0123456789-0123456789-xyz", db_path=str(tmp_path / "test.db"))


@pytest.fixture
def client(settings, clock):
    with TestClient(create_app(settings, clock=clock), follow_redirects=False) as c:
        yield c


# Registers + logs in; returns Authorization header (used from Task 3)
def signup(client, email="a@x.com", password="password1") -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": password})
    r = client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
