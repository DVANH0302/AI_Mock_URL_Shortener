"""Short code generation and validation (spec: 7-char base62 codes)."""
import re
import secrets
import string

CODE_LENGTH = 7
ALPHABET = string.ascii_letters + string.digits  # 26 + 26 + 10 = 62 chars
_CODE_RE = re.compile(rf"[A-Za-z0-9]{{{CODE_LENGTH}}}")


def generate_code() -> str:
    # secrets (CSPRNG) so codes are not guessable/enumerable
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def is_valid_code(code: str) -> bool:
    # spec §4: a code that is not 7 base62 chars is a 404 without touching the DB
    return _CODE_RE.fullmatch(code) is not None
