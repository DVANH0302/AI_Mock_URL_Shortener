# URL Shortener – Spec

A small prototype to practice the system design interview. It is not a production service.
Stack: Python, FastAPI, SQLite, pytest. Rate limiter is in-memory.

## 1. Requirements

| ID | Requirement |
|---|---|
| R1 | A user can register with email + password. |
| R2 | A user can log in and gets a JWT access token. |
| R3 | A logged-in user can create a short URL from a long URL. Same long URL submitted again creates a new short URL each time. |
| R4 | Anyone can open a short URL and is redirected (302) to the long URL. No login needed. |
| R5 | A logged-in user can list and view their own links. |
| R6 | A logged-in user can update the long URL of their own link. The code does not change. |
| R7 | A logged-in user can delete their own link. After deletion the short URL stops working. |
| R8 | The API is rate limited and returns 429 when the limit is exceeded. |

**Out of scope:** custom alias, link expiration (TTL), malicious link detection, QR code / custom domain, analytics, password reset, email verification, refresh tokens.

**Non-functional (prototype level):** redirect is a single indexed lookup; short codes are random and hard to guess; data survives a restart (SQLite file).

## 2. Decisions (my calls, change if you disagree)

- **Auth:** email + password. Password is hashed (bcrypt). Login returns a JWT (HS256, expires in 1 hour). Sent as `Authorization: Bearer <token>`. Secret comes from env var `JWT_SECRET`.
- **Short code:** random 7 characters, base62 (`0-9a-zA-Z`), case-sensitive. DB unique constraint on `code`. On collision retry up to 5 times, then return 500.
- **Redirect:** 302, so click tracking can be added later.
- **Delete:** hard delete.
- **Someone else's link** returns 403. A code that does not exist returns 404.
- **Email** is trimmed and lowercased before use.
- **Error format** for every non-2xx response: `{"error": {"code": "<machine_code>", "message": "<text>"}}`
- **Config (env vars, with defaults):** `BASE_URL=http://localhost:8000`, `JWT_SECRET` (required), `DB_PATH=app.db`.

## 3. API

| Method | Path | Auth | Success |
|---|---|---|---|
| POST | `/auth/register` | no | 201 `{user_id, email}` |
| POST | `/auth/login` | no | 200 `{access_token, token_type: "bearer", expires_in: 3600}` |
| POST | `/urls` | yes | 201 `{code, short_url, long_url, created_at}` |
| GET | `/{code}` | no | 302 with `Location: <long_url>` |
| GET | `/urls` | yes | 200 `{items: [...], limit, offset, total}`. Own links only, newest first. Query: `limit` (default 20, max 100), `offset` (default 0). |
| GET | `/urls/{code}` | yes | 200 `{code, short_url, long_url, created_at}` |
| PUT | `/urls/{code}` | yes | 200 same body as above. Body: `{long_url}` |
| DELETE | `/urls/{code}` | yes | 204 |

Codes are always 7 characters, so they never clash with the paths `/urls` and `/auth`.

## 4. Rules and Edge Cases

### Long URL validation (R3, R6)
Valid: starts with `http://` or `https://`, has a host, no spaces inside, max 2048 characters. Leading/trailing spaces are trimmed first.

### Error table

| Case | Status | `error.code` |
|---|---|---|
| Register: email already used | 409 | `email_taken` |
| Register: invalid email format | 422 | `invalid_email` |
| Register: password shorter than 8 chars | 422 | `weak_password` |
| Login: unknown email OR wrong password (same message for both) | 401 | `invalid_credentials` |
| Protected endpoint: no token, malformed token, bad signature, or expired token | 401 | `unauthorized` (also header `WWW-Authenticate: Bearer`) |
| Create/update: `long_url` missing, empty, or not a string | 422 | `invalid_url` |
| Create/update: scheme is not http/https (e.g. `javascript:`, `ftp:`) | 422 | `invalid_url` |
| Create/update: URL longer than 2048 chars | 422 | `invalid_url` |
| Create/update: URL points to the shortener itself (host equals the host in `BASE_URL`) | 422 | `invalid_url` |
| Redirect: code does not exist, was deleted, or is not 7 base62 chars | 404 | `not_found` |
| View/update/delete: code does not exist | 404 | `not_found` |
| View/update/delete: link belongs to another user | 403 | `forbidden` |
| Create: 5 collisions in a row | 500 | `code_generation_failed` |
| Rate limit exceeded | 429 | `rate_limited` (also header `Retry-After: <seconds>`) |

### Other behaviour
- Same long URL submitted twice by the same user gives two different codes (both 201).
- Updating a link to the same long URL it already has is fine (200).
- `GET /urls` for a user with no links returns `items: []`, `total: 0`.
- `limit` outside 1–100 or negative `offset` gives 422 `invalid_param`.
- Two users can have links to the same long URL. Each link belongs only to its creator.
- Two simultaneous registrations with the same email: exactly one gets 201, the other 409.
- Passwords are never stored in plain text and never appear in any response or log.

### Rate limits (fixed window of 1 minute, defaults, configurable by env var)

| Scope | Key | Limit |
|---|---|---|
| `/auth/register`, `/auth/login` | client IP | 10 / min |
| Redirect `GET /{code}` | client IP | 600 / min |
| Other endpoints (need login) | user id | 60 / min |

## 5. Definition of Done

The prototype is done when all of these are true:

1. One command starts the service (`uvicorn app.main:app`) and `/docs` loads.
2. One command runs all tests (`pytest`) and every test passes.
3. Every requirement R1–R8 has at least one test, and every row in the error table has a test (see section 6).
4. The manual smoke test (below) works against the running service.
5. A README explains setup, how to run, and how to run the tests.
6. No secrets in code: `JWT_SECRET` comes from the environment. Tests set their own.
7. Tests do not depend on each other, and use a fresh temporary database each run.

### Manual smoke test
1. Register, then log in and copy the token.
2. `POST /urls` with `https://example.com` and copy the `short_url`.
3. Open the short URL (`curl -i`) and see 302 with `Location: https://example.com`.
4. `PUT` a new long URL, open the short URL again, see the new `Location`.
5. `DELETE` the link, open the short URL again, see 404.

## 6. Test Plan

Each row is one test (pytest). The Req column links it to a requirement.

| ID | Req | Test | Expected |
|---|---|---|---|
| T01 | R1 | Register with valid email + password | 201, no password in body |
| T02 | R1 | Register same email twice | second is 409 `email_taken` |
| T03 | R1 | Register `A@x.com`, then `a@x.com` | 409 (email is lowercased) |
| T04 | R1 | Register with bad email | 422 `invalid_email` |
| T05 | R1 | Register with 7-char password | 422 `weak_password` |
| T06 | R1 | Two parallel registrations, same email | one 201, one 409 |
| T07 | R1 | Check the DB row after register | password is hashed, not plain |
| T08 | R2 | Login with correct credentials | 200 with token, `expires_in` 3600 |
| T09 | R2 | Login with wrong password | 401 `invalid_credentials` |
| T10 | R2 | Login with unknown email | 401, same body as T09 |
| T11 | R2 | Call protected endpoint without token | 401 `unauthorized` |
| T12 | R2 | Call with tampered token | 401 |
| T13 | R2 | Call with expired token | 401 |
| T14 | R3 | Create link with valid https URL | 201, code is 7 base62 chars, `short_url` = `BASE_URL/code` |
| T15 | R3 | Create same long URL twice | 201 both, two different codes |
| T16 | R3 | URL with leading/trailing spaces | 201, stored trimmed |
| T17 | R3 | Missing / empty `long_url` | 422 `invalid_url` |
| T18 | R3 | `javascript:alert(1)` and `ftp://x.com` | 422 `invalid_url` |
| T19 | R3 | URL of 2049 chars (and 2048 chars is OK) | 422 / 201 |
| T20 | R3 | URL pointing to `BASE_URL` host | 422 `invalid_url` |
| T21 | R3 | Force code collision (patched generator returns same code) | retries and succeeds |
| T22 | R3 | Generator always collides | 500 `code_generation_failed` after 5 tries |
| T23 | R4 | Open a valid short URL (no token) | 302, correct `Location` |
| T24 | R4 | Open unknown code | 404 `not_found` |
| T25 | R4 | Open malformed code (wrong length, symbols) | 404 |
| T26 | R4 | Open code after delete | 404 |
| T27 | R4 | Open code after update | 302 to the new URL |
| T28 | R5 | List links with 2 users, each with links | each user sees only their own |
| T29 | R5 | List with no links | `items: []`, `total: 0` |
| T30 | R5 | List pagination (`limit=2&offset=2`) and newest first | correct page and order |
| T31 | R5 | `limit=0`, `limit=101`, `offset=-1` | 422 `invalid_param` |
| T32 | R5 | View own link | 200 |
| T33 | R5 | View another user's link | 403 `forbidden` |
| T34 | R5 | View unknown code | 404 |
| T35 | R6 | Update own link with valid URL | 200, same code, new URL |
| T36 | R6 | Update with invalid URL | 422, link unchanged |
| T37 | R6 | Update another user's link | 403, link unchanged |
| T38 | R6 | Update unknown code | 404 |
| T39 | R7 | Delete own link | 204, then view returns 404 |
| T40 | R7 | Delete another user's link | 403, link still works |
| T41 | R7 | Delete the same link twice | second is 404 |
| T42 | R8 | 11th login attempt in 1 minute from same IP | 429 with `Retry-After` |
| T43 | R8 | 61st authenticated request in 1 minute by one user | 429 |
| T44 | R8 | User A is rate limited, user B still works | B gets 200 |
| T45 | R8 | Rate limit resets after the window (fake clock) | requests succeed again |

## 7. Interview Notes (how this scales; not built)

Scale assumptions to confirm with the interviewer:

| Item | Value |
|---|---|
| New URLs | 100M / month (~40 writes/s) |
| Read : Write | 100 : 1 (~4,000 redirects/s) |
| Retention | 5 years |
| Storage | ~3 TB (500 B per record) |
| Short code | 7 chars base62 → 62^7 ≈ 3.5T combinations |

What would change for production:
- **Redirect path:** put a cache (Redis) in front of the DB; reads are 100x writes and a few links are very hot. A delete or update must invalidate the cache.
- **Code generation:** random + retry works at this scale, but a counter/ID generator + base62 avoids collisions and removes the retry. Trade-off: sequential codes are guessable unless shuffled.
- **Database:** replicate for reads, shard by `code` when storage grows. Availability matters more than strict consistency for redirects.
- **Rate limiting:** needs a shared store (Redis) with token bucket or sliding window, not in-memory per process.
- **301 vs 302:** 301 is cached by browsers (less load, no tracking); 302 keeps every click visible to the server.
- **403 vs 404 for other people's links:** 403 is clearer for the API user, 404 hides that the code exists. This prototype uses 403.
- **Hard vs soft delete:** hard delete is simple, but soft delete allows undo and avoids reusing a code.
