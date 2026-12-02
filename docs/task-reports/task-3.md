# Task 3: Password hashing, JWT, register and login

**Status:** ✅ Approved (with a follow-up fix, see below) · **Commits:** `428654f` feat: register, login, JWT auth · **Tests after this task:** 55 passing

> **Follow-up fix:** the controller found that login applied the password-length policy ([auth.py](../../app/auth.py) originally called `check_password` in `login`). You approved a fix: "login no longer applies password policy". `git log` already shows commit `829778d` for it (a later report will cover it). **This report describes Task 3 as approved at `428654f`.** Line numbers below point at the current files, which include that fix. The fix changed only `login()` in `app/auth.py` and added one test at the end of `tests/test_auth.py`.

## What was built
- `POST /auth/register`: validates email and password, stores a bcrypt hash, and returns 201 `{user_id, email}`. The password is never echoed.
- `POST /auth/login`: returns a 1-hour HS256 JWT. An unknown email, a wrong password and malformed input all give the same 401 `invalid_credentials`.
- Password hashing that handles passwords longer than 72 bytes (SHA-256 pre-hash, then bcrypt).
- `decode_token`: any bad, expired, tampered or malformed token gives one 401 `unauthorized` with `WWW-Authenticate: Bearer`.
- `get_current_user`, a dependency that parses the `Authorization` header and checks the user still exists. Task 4 onwards use it.

## Spec coverage
| Spec item | Where in code | Test(s) |
|---|---|---|
| R1 / T01 register ok, no password in body | [app/auth.py:23](../../app/auth.py#L23) | [test_register_ok](../../tests/test_auth.py#L13) |
| T02 duplicate email gives 409 | [app/auth.py:33](../../app/auth.py#L33) | [test_register_duplicate](../../tests/test_auth.py#L22) |
| T03 case-insensitive duplicate | [app/validation.py:17](../../app/validation.py#L17) | [test_register_case_insensitive_duplicate](../../tests/test_auth.py#L30) |
| T04 bad email gives 422 | [app/validation.py:13](../../app/validation.py#L13) | [test_register_bad_email](../../tests/test_auth.py#L36) |
| T05 weak password gives 422 | [app/auth.py:26](../../app/auth.py#L26) | [test_register_weak_password](../../tests/test_auth.py#L43) |
| T06 parallel same-email register gives 201 and 409 | [app/auth.py:27](../../app/auth.py#L27) (UNIQUE constraint, no check-then-insert) | [test_register_concurrent_same_email](../../tests/test_auth.py#L50) |
| T07 password hashed in the DB | [app/security.py:18](../../app/security.py#L18) | [test_password_stored_hashed](../../tests/test_auth.py#L57) |
| R2 / T08 login returns a token, `expires_in` 3600 | [app/auth.py:44](../../app/auth.py#L44) | [test_login_ok](../../tests/test_auth.py#L69) |
| T09 wrong password gives 401 | [app/auth.py:55](../../app/auth.py#L55) | [test_login_wrong_password](../../tests/test_auth.py#L80) |
| T10 unknown email gives the same body as T09 | [app/auth.py:39](../../app/auth.py#L39) | [test_login_unknown_email_same_body](../../tests/test_auth.py#L88) |
| Login never returns 422 (spec §4) | [app/auth.py:46](../../app/auth.py#L46) | [test_login_malformed_input_is_401_not_422](../../tests/test_auth.py#L97) |
| Review Focus 1: passwords over 72 bytes | [app/security.py:13](../../app/security.py#L13) | [test_long_unicode_password_roundtrip](../../tests/test_security.py#L20), [test_register_login_long_unicode_password](../../tests/test_auth.py#L105) |
| T11–T13 token failures (middle layer; HTTP-level tests are in Task 4) | [app/security.py:40](../../app/security.py#L40), [app/auth.py:62](../../app/auth.py#L62) | [test_token_roundtrip](../../tests/test_security.py#L27), [test_expired_token_rejected](../../tests/test_security.py#L32), [test_tampered_token_rejected](../../tests/test_security.py#L39) |

## Read the code in this order
1. [app/security.py](../../app/security.py): `_prehash` (line 13), `create_token` (line 29), `decode_token` (line 40). Look at the pinned algorithm and the single 401 for every failure.
2. [app/auth.py:23](../../app/auth.py#L23) `register`: look at how the UNIQUE constraint turns into 409 with no pre-check.
3. [app/auth.py:44](../../app/auth.py#L44) `login`: look at the single 401 for every failure. (At `428654f` this function also called `check_password`; see the follow-up note.)
4. [app/auth.py:62](../../app/auth.py#L62) `get_current_user`: header parsing, then token decode, then the user lookup.
5. [tests/test_auth.py](../../tests/test_auth.py): T06, the concurrency test, is the most interesting.
6. [tests/test_security.py](../../tests/test_security.py): the token unit tests.

## Key decisions (and why)
- **bcrypt with a SHA-256 pre-hash.** bcrypt only reads the first 72 bytes, so long passwords would collide. Hashing first removes that limit (Review Focus 1).
- **JWTs use wall-clock time, not the injected fake clock.** PyJWT checks `exp` against real time, so a token made at fake time 1,000,000 would look expired. The fake clock is only for the rate limiter. T13 builds an expired token with `create_token(now=...)`. (Controller ruling.)
- **A malformed or non-object JSON body on login gives 422 `invalid_request`.** The plan said "login never returns 422". The controller ruled that this sentence is about field values (bad email or password). Body-shape errors are the global `invalid_request` class, and the spec is silent. Cost if wrong: a small handler change.
- **No dummy bcrypt for an unknown email.** Timing therefore differs slightly between "unknown email" and "wrong password". The spec only requires the same response body. Parked for final review.
- The `unauthorized()` helper is shared, so the token decoder and `get_current_user` give a byte-identical 401.
- The conftest `jwt_secret` was lengthened to 32+ bytes to silence PyJWT's key-length warning.

## Automated review result
**Verdict:** Approved. One Important finding, resolved by ruling:
- **Important: login with a malformed or invalid-JSON body returns 422 `invalid_request`, while the plan says "login never returns 422".** Ruled: keep the 422 for body-shape errors, as explained above.

Minors deferred to final review:
- No dummy bcrypt for an unknown email (timing enumeration).
- The `Authorization` header is parsed with `split(" ")`, so extra whitespace is rejected. Using `split()` would be more forgiving.
- Import order in `factory.py`; T06 shares one `TestClient` across threads; the extra `iat` claim in the JWT (harmless).

Also noted: the tamper tests flip the last character of the token. That is the Task 4 deferred item, and it applies here too (see Task 4).

## Verify it yourself
```
.venv\Scripts\python.exe -m pytest tests/test_security.py tests/test_auth.py -v
git show 428654f --stat
git show 428654f:app/auth.py
```
Manual check: run the server, then register and log in at http://localhost:8000/docs. Paste the token into https://jwt.io and check `sub`, `iat` and `exp` (`exp - iat` is 3600).

## Your review checklist
- [app/security.py:15](../../app/security.py#L15): does the pre-hash really remove the 72-byte limit, and is base64 needed (hint: NUL bytes)?
- [app/security.py:43](../../app/security.py#L43): `algorithms=["HS256"]` is pinned. What attack does that stop? Also check that `exp` and `sub` are required.
- [app/auth.py:54](../../app/auth.py#L54): an unknown email returns without running bcrypt, while a wrong password runs it. How measurable is that difference, and is the deferral acceptable for a prototype?
- [app/auth.py:64](../../app/auth.py#L64): `split(" ")` with a length check. Which headers does this reject that a real client might send?
- [app/auth.py:33](../../app/auth.py#L33): catching `IntegrityError` assumes the email is the only possible violation. Is that true in this schema?
