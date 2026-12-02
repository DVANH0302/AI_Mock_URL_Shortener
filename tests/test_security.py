"""Unit tests for password hashing and JWT helpers (spec §2, Review Focus 1)."""
import time

import pytest

from app.config import Settings
from app.errors import ApiError
from app.security import create_token, decode_token, hash_password, verify_password

S = Settings(jwt_secret="test-secret-0123456789-0123456789-xyz", db_path="unused")


def test_hash_roundtrip():
    """R1: bcrypt hash verifies right password, rejects wrong one."""
    h = hash_password("password1")
    assert verify_password("password1", h)
    assert not verify_password("wrong", h)


def test_long_unicode_password_roundtrip():
    """Review Focus 1: >72-byte unicode password works via SHA-256 pre-hash."""
    pw = "mậtkhẩu" * 20
    assert len(pw.encode()) > 72
    assert verify_password(pw, hash_password(pw))


def test_token_roundtrip():
    """R2: token carries the user id."""
    assert decode_token(create_token(7, S), S) == 7


def test_expired_token_rejected():
    """R2: token older than the 3600s TTL is rejected with 401."""
    with pytest.raises(ApiError) as e:
        decode_token(create_token(7, S, now=time.time() - 3601), S)
    assert e.value.status == 401


def test_tampered_token_rejected():
    """R2: a modified signature is rejected with 401."""
    t = create_token(7, S)
    # flip a middle signature char: the last b64url char has unused bits, so flipping it can be a no-op
    head, payload, sig = t.split(".")
    sig = sig[:10] + ("A" if sig[10] != "A" else "B") + sig[11:]
    bad = ".".join([head, payload, sig])
    with pytest.raises(ApiError) as e:
        decode_token(bad, S)
    assert e.value.status == 401
