import pytest

from app.codes import ALPHABET, CODE_LENGTH, generate_code, is_valid_code
from app.errors import ApiError
from app.validation import check_password, normalize_email, validate_long_url

BASE = "http://localhost:8000"
_PREFIX = "https://e.com/"
URL_2048 = _PREFIX + "a" * (2048 - len(_PREFIX))


def test_normalize_email_trims_and_lowercases():
    """Email is trimmed and lowercased."""
    assert normalize_email("  A@X.com ") == "a@x.com"


@pytest.mark.parametrize("raw", ["no-at", "a@b", "", None, 123, "a b@x.com", "a@" + "x" * 252 + ".com"])
def test_normalize_email_rejects_invalid(raw):
    """Bad shape, non-str, or over 254 chars gives 422 invalid_email."""
    with pytest.raises(ApiError) as e:
        normalize_email(raw)
    assert (e.value.status, e.value.code) == (422, "invalid_email")


def test_check_password_accepts_8_chars():
    """An 8-character password is returned unchanged (boundary)."""
    assert check_password("12345678") == "12345678"


@pytest.mark.parametrize("raw", ["1234567", None, 12345678])
def test_check_password_rejects_weak(raw):
    """Under 8 chars or non-str gives 422 weak_password."""
    with pytest.raises(ApiError) as e:
        check_password(raw)
    assert (e.value.status, e.value.code) == (422, "weak_password")


@pytest.mark.parametrize(
    "raw, expected",
    [
        (" https://example.com/a?b=1 ", "https://example.com/a?b=1"),
        ("HTTPS://Example.com", "HTTPS://Example.com"),
        (URL_2048, URL_2048),
    ],
)
def test_validate_long_url_accepts(raw, expected):
    """Valid URLs (trimmed, uppercase scheme, exactly 2048 chars) are accepted."""
    assert validate_long_url(raw, BASE) == expected


@pytest.mark.parametrize(
    "raw",
    [
        URL_2048 + "a", "", "   ", None, 42, "javascript:alert(1)", "ftp://x.com", "https://",
        "https://exa mple.com", "http://localhost:8000/abc", "http://LOCALHOST:9999/x",
        "http://localhost./x", "http://localhost%2e/x",
    ],
)
def test_validate_long_url_rejects(raw):
    """Spec §4 violations (length, type, scheme, host, spaces, self-link) give 422 invalid_url."""
    with pytest.raises(ApiError) as e:
        validate_long_url(raw, BASE)
    assert (e.value.status, e.value.code) == (422, "invalid_url")


def test_generate_code_valid_and_distinct():
    """1000 generated codes are all valid and (almost) all distinct."""
    codes = [generate_code() for _ in range(1000)]
    assert all(is_valid_code(c) for c in codes)
    assert len(set(codes)) > 990


def test_code_constants():
    """Code is 7 chars from a 62-char alphabet."""
    assert (CODE_LENGTH, len(set(ALPHABET))) == (7, 62)


@pytest.mark.parametrize("code, ok", [("abcDEF1", True), ("abc", False), ("abcdefgh", False), ("abc-ef1", False), ("urls", False)])
def test_is_valid_code(code, ok):
    """Only exactly 7 alphanumeric chars are valid codes."""
    assert is_valid_code(code) is ok
