# Task 4: Create short URL and redirect

**Status:** ✅ Approved · **Commits:** `ad22d40` feat: create short URL and redirect · **Tests after this task:** 79 passing

## What was built
- `POST /urls` (login required): validates the long URL, generates a 7-character code, stores the link and returns `{code, short_url, long_url, created_at}`.
- Code collisions are handled with a retry loop of up to 5 attempts, then a 500 `code_generation_failed`.
- `GET /{code}`: a public 302 redirect to the stored URL. A malformed or unknown code gives 404 (the malformed check runs before any DB query).
- The router order in the factory puts the catch-all `/{code}` last, so `/urls`, `/auth/*` and `/docs` match first.
- HTTP-level tests for the auth guard: missing, tampered, expired and malformed tokens.

## Spec coverage
| Spec item | Where in code | Test(s) |
|---|---|---|
| T11 no token gives 401, with `WWW-Authenticate: Bearer` | [app/auth.py:62](../../app/auth.py#L62) | [test_create_requires_token](../../tests/test_links_create.py#L16) |
| T12 tampered token gives 401 | [app/security.py:40](../../app/security.py#L40) | [test_tampered_token](../../tests/test_links_create.py#L24) |
| T13 expired token gives 401 | [app/security.py:43](../../app/security.py#L43) | [test_expired_token](../../tests/test_links_create.py#L32) |
| RF4 bad auth headers (Basic, empty Bearer, unknown user, non-numeric `sub`) | [app/auth.py:64](../../app/auth.py#L64), [app/auth.py:68](../../app/auth.py#L68) | [test_bad_auth_headers](../../tests/test_links_create.py#L40) |
| R3 / T14 create ok, `short_url` = `BASE_URL/code` | [app/links.py:51](../../app/links.py#L51), [app/links.py:42](../../app/links.py#L42) | [test_create_ok](../../tests/test_links_create.py#L51) |
| T15 same URL twice gives two codes | [app/links.py:26](../../app/links.py#L26) | [test_same_url_twice_new_codes](../../tests/test_links_create.py#L61) |
| T16 URL is trimmed | [app/validation.py:34](../../app/validation.py#L34) | [test_url_trimmed](../../tests/test_links_create.py#L69) |
| T17 missing, empty or non-string `long_url` gives 422 `invalid_url` | [app/links.py:22](../../app/links.py#L22) | [test_missing_or_empty_url](../../tests/test_links_create.py#L76) |
| T18 bad scheme | [app/validation.py:44](../../app/validation.py#L44) | [test_bad_scheme](../../tests/test_links_create.py#L84) |
| T19 2048 characters accepted, 2049 rejected | [app/validation.py:35](../../app/validation.py#L35) | [test_url_length_limit](../../tests/test_links_create.py#L91) |
| T20 self-link rejected | [app/validation.py:47](../../app/validation.py#L47) | [test_self_url_rejected](../../tests/test_links_create.py#L101) |
| T21 collision retry succeeds | [app/links.py:28](../../app/links.py#L28) | [test_collision_retries](../../tests/test_links_create.py#L108) |
| T22 5 collisions gives 500 `code_generation_failed` | [app/links.py:39](../../app/links.py#L39) | [test_collision_gives_up](../../tests/test_links_create.py#L119) |
| R4 / T23 redirect 302 with no token | [app/links.py:131](../../app/links.py#L131) | [test_redirect_ok](../../tests/test_links_create.py#L137) |
| T24 unknown code gives 404 | [app/links.py:135](../../app/links.py#L135) | [test_redirect_unknown](../../tests/test_links_create.py#L145) |
| T25 malformed code gives 404 | [app/links.py:133](../../app/links.py#L133) | [test_redirect_malformed](../../tests/test_links_create.py#L153) |
| RF2 non-object or empty body gives 422 `invalid_request` | [app/links.py:53](../../app/links.py#L53), [app/errors.py:28](../../app/errors.py#L28) | [test_body_not_object](../../tests/test_links_create.py#L159) |

## Read the code in this order
1. [app/links.py:26](../../app/links.py#L26) `insert_link`: the retry loop. Look at the `IntegrityError` catch and the fall-through to a 500.
2. [app/links.py:51](../../app/links.py#L51) `create_link`: validate, then insert, then respond. Note the required `body` parameter (line 53).
3. [app/links.py:131](../../app/links.py#L131) `redirect`: a single indexed lookup, with the malformed check first.
4. [app/factory.py:20](../../app/factory.py#L20): the router order, with the catch-all last.
5. [tests/test_links_create.py:108](../../tests/test_links_create.py#L108): the collision tests, which monkeypatch `app.links.generate_code`.

## Key decisions (and why)
- **`insert_link` has no check-then-insert.** It inserts and relies on the UNIQUE constraint, so two simultaneous requests can't get the same code. It is the same pattern as registration.
- **`generate_code` is imported by name and called as a module-level name in `app.links`.** This lets tests monkeypatch it to force collisions.
- **The body parameter has no default.** An empty or non-object body therefore fails as 422 `invalid_request` (RF2) instead of falling through to `invalid_url`.
- **Malformed codes return 404 without a DB query.** This keeps the redirect cheap and keeps `/urls` and `/auth` from being treated as codes.
- Ruling carried from setup: "retry up to 5 times" means 5 attempts in total (`MAX_CODE_ATTEMPTS = 5`), and T22 asserts exactly 5 calls.
- `short_url` strips a trailing slash from `BASE_URL`.
- The redirect is a 302, so click tracking can be added later.

## Automated review result
**Verdict:** Approved, review clean. Minors deferred to final review:
- The `IntegrityError` retry catches any integrity error, not only a UNIQUE violation on `code`. A foreign-key failure would be silently retried and end as `code_generation_failed`.
- The tamper tests (T12 in `test_links_create.py` and the one in `test_security.py`) flip the last JWT character. The last base64url character of an HS256 signature has 2 unused bits, so some flips might not change the decoded signature. This could make the test pass or fail unexpectedly. The final review should check it.
- RF4 uses a loop rather than `parametrize`, and one comment contains a unicode arrow ([app/links.py:134](../../app/links.py#L134)).

## Verify it yourself
```
.venv\Scripts\python.exe -m pytest tests/test_links_create.py -v
.venv\Scripts\python.exe -m pytest -q
git show ad22d40 --stat
```
Manual check (smoke test steps 2 and 3): log in at `/docs`, create a link for `https://example.com`, then run `curl -i http://localhost:8000/<code>` and expect `302` with `Location: https://example.com`.

## Your review checklist
- [app/links.py:36](../../app/links.py#L36): the `except` catches every `IntegrityError`. Can any other constraint fail here, such as the `user_id` foreign key? What would the client see?
- [app/links.py:35](../../app/links.py#L35): the commit happens inside the retry loop. What happens if the commit itself fails?
- [app/links.py:133](../../app/links.py#L133): is it right to return 404 for a malformed code before the DB lookup, rather than looking it up and returning 404 anyway? What does this protect?
- [app/factory.py:22](../../app/factory.py#L22): what breaks if `redirect_router` were included before `links.router`? (Hint: `/urls` is 4 characters, so it fails `is_valid_code`.)
- [tests/test_links_create.py:24](../../tests/test_links_create.py#L24): could the "change the last character" tamper test pass for the wrong reason?
