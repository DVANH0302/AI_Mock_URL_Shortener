# Task 2: Input validation and short codes

**Status:** ✅ Approved · **Commits:** `2aa975a` feat: input validation and short code generation · **Tests after this task:** 38 passing

## What was built
- Pure validation functions for email (trim, lowercase, shape, 254-character cap), password (at least 8 characters) and long URL.
- Long-URL rules from the spec: http/https only, must have a host, 1–2048 characters, no whitespace, and must not point at this service's own host.
- A short-code generator: 7 base62 characters from a cryptographically secure random source.
- `is_valid_code`, so malformed codes can be rejected as 404 before any DB query.
- A pytest filter for third-party warning noise.

## Spec coverage
| Spec item | Where in code | Test(s) |
|---|---|---|
| §4 Long URL validation (R3, R6) | [app/validation.py:30](../../app/validation.py#L30) | [test_validate_long_url_accepts](../../tests/test_validation.py#L46), [test_validate_long_url_rejects](../../tests/test_validation.py#L58) |
| §4 Self-link rejected (T20 logic) | [app/validation.py:47](../../app/validation.py#L47) | [test_validate_long_url_rejects](../../tests/test_validation.py#L58) |
| §4 `invalid_email` | [app/validation.py:13](../../app/validation.py#L13) | [test_normalize_email_trims_and_lowercases](../../tests/test_validation.py#L12), [test_normalize_email_rejects_invalid](../../tests/test_validation.py#L18) |
| §4 `weak_password` (8 characters) | [app/validation.py:23](../../app/validation.py#L23) | [test_check_password_accepts_8_chars](../../tests/test_validation.py#L25), [test_check_password_rejects_weak](../../tests/test_validation.py#L31) |
| §2 7-char base62, hard to guess | [app/codes.py:11](../../app/codes.py#L11) | [test_generate_code_valid_and_distinct](../../tests/test_validation.py#L65), [test_code_constants](../../tests/test_validation.py#L72) |
| §4 Malformed code gives 404 (T25 logic) | [app/codes.py:16](../../app/codes.py#L16) | [test_is_valid_code](../../tests/test_validation.py#L78) |

## Read the code in this order
1. [app/validation.py:30](../../app/validation.py#L30) `validate_long_url`: follow the checks in order (type, trim, length, whitespace, scheme and host, self-link).
2. [app/validation.py:13](../../app/validation.py#L13) `normalize_email` and [app/validation.py:23](../../app/validation.py#L23) `check_password`: small, but Task 3 depends on them.
3. [app/codes.py](../../app/codes.py): the alphabet, generator and regex.
4. [tests/test_validation.py](../../tests/test_validation.py): the parametrized accept and reject tables, which follow the brief's table.
5. [pytest.ini](../../pytest.ini): the warning filter.

## Key decisions (and why)
- Validation functions take `object`, not `str`. A wrong type is reported as the specific error (`invalid_email`, `weak_password`, `invalid_url`) rather than a generic Pydantic 422.
- Codes use `secrets.choice`, not `random`, so codes can't be predicted.
- The self-link check compares hostnames only, ignoring port and case. This is what the spec says: "host equals the host in BASE_URL".
- A malformed IPv6 URL raises `ValueError` inside `urlsplit`. The implementer mapped it to `invalid_url`, an extra beyond the brief.
- The scheme check is case-insensitive and the URL is returned unchanged, not normalized.
- Ruling (controller): the third-party starlette/httpx `DeprecationWarning` is silenced through `pytest.ini`, scoped to that one message.
- Ruling (controller, setup): "retry up to 5 times" in the spec means 5 attempts in total (the plan is explicit and tests pin it). It is used in Task 4.

## Automated review result
**Verdict:** Approved, review clean. Minors deferred to final review:
- The `pytest.ini` filter has no warning category. Deferred.
- No test for an accepted 254-character email (only the rejected oversize case). Deferred.
- The self-link check compares the literal hostname, so `localhost.` or `127.0.0.1` get past it. The plan mandates this behaviour. Deferred.
- `_CODE_RE` hard-codes the character class instead of deriving it from `ALPHABET`. Deferred.

## Verify it yourself
```
.venv\Scripts\python.exe -m pytest tests/test_validation.py -v
.venv\Scripts\python.exe -m pytest -q
git show 2aa975a --stat
```
Manual check: `.venv\Scripts\python.exe -c "from app.validation import validate_long_url as v; print(v('HTTPS://Example.com', 'http://localhost:8000'))"`, then try `http://LOCALHOST:9999/x` and expect an `ApiError`.

## Your review checklist
- [app/validation.py:47](../../app/validation.py#L47): `http://127.0.0.1:8000/x` passes when `BASE_URL` is `localhost`. Is that acceptable for a prototype, and what would you say about it in an interview?
- [app/validation.py:7](../../app/validation.py#L7): the email regex is deliberately loose. Do you agree that fully validating emails belongs to a verification email, which is out of scope?
- [app/validation.py:37](../../app/validation.py#L37): the whitespace check runs after the trim. Does that cover internal spaces and tabs?
- [app/codes.py:13](../../app/codes.py#L13): 62^7 is about 3.5 trillion. Can you explain why guessing a code is impractical but collisions still need handling?
- [app/validation.py:42](../../app/validation.py#L42): does catching `ValueError` cover everything `urlsplit` can throw?
