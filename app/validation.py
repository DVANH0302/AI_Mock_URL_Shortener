"""Input validation for email, password and long URLs (spec §4); raises ApiError(422)."""
import re
from urllib.parse import unquote, urlsplit

from app.errors import ApiError

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_EMAIL_LEN = 254
MIN_PASSWORD_LEN = 8
MAX_URL_LEN = 2048


def normalize_email(raw: object) -> str:
    # spec §4: invalid_email on non-str, bad shape, or >254 chars; stored trimmed + lowercase
    if not isinstance(raw, str):
        raise ApiError(422, "invalid_email", "email must be a string")
    email = raw.strip().lower()
    if len(email) > MAX_EMAIL_LEN or not _EMAIL_RE.match(email):
        raise ApiError(422, "invalid_email", "email is not a valid address")
    return email


def check_password(raw: object) -> str:
    # spec §4: weak_password if shorter than 8 chars (no other complexity rules)
    if not isinstance(raw, str) or len(raw) < MIN_PASSWORD_LEN:
        raise ApiError(422, "weak_password", f"password must be at least {MIN_PASSWORD_LEN} characters")
    return raw


def validate_long_url(raw: object, base_url: str) -> str:
    # spec §4: http/https only, has host, max 2048 chars, no whitespace; trimmed first
    if not isinstance(raw, str):
        raise ApiError(422, "invalid_url", "long_url must be a string")
    url = raw.strip()
    if not 1 <= len(url) <= MAX_URL_LEN:
        raise ApiError(422, "invalid_url", f"long_url must be 1-{MAX_URL_LEN} characters")
    if any(c.isspace() for c in url):
        raise ApiError(422, "invalid_url", "long_url must not contain whitespace")
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:  # e.g. malformed IPv6 brackets
        raise ApiError(422, "invalid_url", "long_url is not a valid URL") from None
    if parts.scheme.lower() not in ("http", "https") or not host:
        raise ApiError(422, "invalid_url", "long_url must be an http(s) URL with a host")
    # self-link check: compare hostnames (already lowercased), ignore port; strip %-escapes and trailing dot
    # (IP aliases such as 127.0.0.1 are out of scope for the prototype)
    if unquote(host).rstrip(".") == unquote(urlsplit(base_url).hostname or "").rstrip("."):
        raise ApiError(422, "invalid_url", "long_url must not point to this service")
    return url
