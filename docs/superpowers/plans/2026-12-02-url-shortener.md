# URL Shortener Prototype Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the URL shortener prototype described in `spec.md`, with all 45 tests (T01–T45) passing.

**Architecture:** FastAPI app built by a factory (`create_app(settings, clock)`) so tests get a fresh app, a temporary SQLite file and a fake clock. Raw `sqlite3` (no ORM), one connection per request. Each file has one job: config, errors, db, validation, codes, security, auth routes, link routes, rate limiter.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, uvicorn, sqlite3 (stdlib), PyJWT, bcrypt, pytest, httpx (for TestClient).

**Spec:** `c:\Code\ai-system-design\mock_interview\spec.md` (read it alongside this plan; section numbers below refer to it).

## Context

The user is practicing for a system design mock interview. Brainstorming produced an approved spec for a small URL shortener prototype (option A: a plain working API, JWT auth). This plan turns that spec into code, with tests that prove the Definition of Done (spec §5).

## Global Constraints

- Every non-2xx response body: `{"error": {"code": "<machine_code>", "message": "<text>"}}`.
- Env vars: `JWT_SECRET` (required, app refuses to start without it), `BASE_URL` (default `http://localhost:8000`), `DB_PATH` (default `app.db`), `RATE_AUTH_PER_MIN` (10), `RATE_REDIRECT_PER_MIN` (600), `RATE_USER_PER_MIN` (60).
- JWT: HS256, `exp` = issue time + 3600 s, `sub` = user id as a string, header `Authorization: Bearer <token>`.
- Short code: 7 characters from `0-9a-zA-Z`, case-sensitive, regex `^[0-9A-Za-z]{7}$`, generated with `secrets`.
- At most 5 insert attempts per create (the first try plus 4 retries); the 5th collision returns 500 `code_generation_failed`.
- Redirect is 302. Delete is a hard delete. Someone else's link returns 403, an unknown or malformed code returns 404.
- Email is trimmed and lowercased. Passwords are bcrypt-hashed and never returned or logged.
- `short_url` = `BASE_URL` (trailing `/` stripped) + `/` + code. `created_at` = ISO 8601 UTC string.
- Start command: `uvicorn app.main:app`. Test command: `python -m pytest`.

## Review Focus

1. **Passwords longer than 72 bytes or with Unicode characters.** bcrypt 4.1+ raises an error on these. Expected: register and login work normally. Fix: pre-hash with SHA-256, then base64, before bcrypt. Test added in Task 3.
2. **A body that isn't a JSON object** (`[]`, plain text, empty). Expected: 422 `invalid_request`, not a 500. Test added in Task 4.
3. **Mixed-case scheme or host** (`HTTPS://Example.com`, `http://LOCALHOST:8000/x`). Expected: valid for the first, and the self-host check still rejects the second. Test added in Task 2.
4. **A validly signed token whose user doesn't exist, or whose `sub` isn't a number; a `Basic` header; or `Bearer` with no token.** Expected: 401, not a 500. Test added in Task 4.
5. **A non-integer query parameter** (`limit=abc`). Expected: 422 `invalid_param`. Test added in Task 5.

---

## File Structure

```
mock_interview/
  spec.md                    (exists)
  requirements.txt
  .gitignore
  README.md                  (Task 7)
  app/
    __init__.py
    config.py      Settings + load_settings()
    errors.py      ApiError + exception handlers
    db.py          connect(), init_db(), get_db dependency
    factory.py     create_app()
    main.py        app = create_app()   (only file that reads env at import)
    validation.py  email / password / long URL checks
    codes.py       short code generation + format check
    security.py    bcrypt + JWT
    auth.py        /auth routes + get_current_user dependency
    links.py       /urls routes + redirect route
    ratelimit.py   FixedWindowLimiter + rate-limit dependencies
  tests/
    conftest.py    FakeClock, settings, client, signup helper
    test_app.py, test_validation.py, test_security.py, test_auth.py,
    test_links_create.py, test_links_manage.py, test_ratelimit.py
  scripts/smoke.py           (Task 7)
```

Tests import from `app.factory`, never `app.main`, so importing doesn't need `JWT_SECRET` and doesn't create `app.db`.

---

### Task 1: Project skeleton, config, errors, database, app factory

**Files:**
- Create: `requirements.txt`, `.gitignore`, `app/__init__.py`, `app/config.py`, `app/errors.py`, `app/db.py`, `app/factory.py`, `app/main.py`, `tests/conftest.py`
- Test: `tests/test_app.py`

**Interfaces:**
- Produces:
  - `config.Settings` (frozen dataclass): `jwt_secret: str`, `base_url: str = "http://localhost:8000"`, `db_path: str = "app.db"`, `jwt_ttl_seconds: int = 3600`, `rate_auth_per_min: int = 10`, `rate_redirect_per_min: int = 600`, `rate_user_per_min: int = 60`
  - `config.load_settings(env: Mapping[str, str] = os.environ) -> Settings` raises `RuntimeError("JWT_SECRET is required")` if missing or empty
  - `errors.ApiError(status: int, code: str, message: str, headers: dict[str, str] | None = None)` (an Exception)
  - `errors.install_error_handlers(app: FastAPI) -> None`
  - `db.init_db(db_path: str) -> None`, `db.connect(db_path: str) -> sqlite3.Connection`, `db.get_db(request: Request) -> Iterator[sqlite3.Connection]` (FastAPI dependency; reads `request.app.state.settings.db_path`, closes after the request)
  - `factory.create_app(settings: Settings | None = None, clock: Callable[[], float] = time.time) -> FastAPI` sets `app.state.settings` and `app.state.clock`, calls `init_db`, installs handlers, includes routers (added in later tasks)
  - conftest fixtures: `clock` (a `FakeClock` with `__call__() -> float` and `advance(seconds: float)`, starting at `1_000_000.0`), `settings(tmp_path)` (`Settings(jwt_secret="test-secret", db_path=str(tmp_path / "test.db"))`), `client` (`TestClient(create_app(settings, clock=clock), follow_redirects=False)` used as a context manager), and the helper `signup(client, email="a@x.com", password="password1") -> dict[str, str]` (registers, logs in, returns `{"Authorization": "Bearer <token>"}`; written now, used from Task 3 on)

- [ ] **Step 1: Set up the folder**

`git init`. `.gitignore`: `.venv/`, `__pycache__/`, `.pytest_cache/`, `*.db`. `requirements.txt`: `fastapi>=0.110`, `uvicorn>=0.29`, `pyjwt>=2.8`, `bcrypt>=4.1`, `httpx>=0.27`, `pytest>=8`. Then `python -m venv .venv`, `.venv\Scripts\Activate.ps1`, `pip install -r requirements.txt`.

- [ ] **Step 2: Write failing tests in `tests/test_app.py`**

```python
def test_docs_loads(client):
    assert client.get("/docs").status_code == 200

def test_unknown_path_uses_error_format(client):
    r = client.get("/no/such/path")
    assert r.status_code == 404
    assert r.json() == {"error": {"code": "not_found", "message": r.json()["error"]["message"]}}

def test_load_settings_requires_jwt_secret():
    with pytest.raises(RuntimeError):
        load_settings({})
    with pytest.raises(RuntimeError):
        load_settings({"JWT_SECRET": ""})

def test_load_settings_reads_env():
    s = load_settings({"JWT_SECRET": "x", "BASE_URL": "http://s.ly", "RATE_USER_PER_MIN": "5"})
    assert (s.base_url, s.rate_user_per_min, s.db_path) == ("http://s.ly", 5, "app.db")

def test_init_db_creates_tables(settings):
    init_db(settings.db_path)
    names = {r[0] for r in connect(settings.db_path).execute("select name from sqlite_master where type='table'")}
    assert {"users", "urls"} <= names
```

- [ ] **Step 3: Run and confirm they fail**

Run: `python -m pytest tests/test_app.py -v`. Expected: FAIL (ImportError).

- [ ] **Step 4: Implement the Task 1 files**

- Schema (`CREATE TABLE IF NOT EXISTS`): `users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)`; `urls(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, long_url TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL)`; index on `urls(user_id)`. `urls.id` gives a stable "newest first" order.
- `connect`: `sqlite3.connect(path, timeout=5, check_same_thread=False)`, `row_factory = sqlite3.Row`, `PRAGMA foreign_keys = ON`.
- Error handlers:
  - `ApiError` returns its own status, code, message and headers.
  - `RequestValidationError` returns 422, with code `invalid_param` if any error's `loc[0] == "query"`, otherwise `invalid_request`.
  - Starlette `HTTPException` returns 404 `not_found`, 405 `method_not_allowed`, anything else `http_error`.
- `main.py`: `app = create_app(load_settings())`.

- [ ] **Step 5: Run and confirm they pass**

Run: `python -m pytest tests/test_app.py -v`. Expected: 5 passed.

- [ ] **Step 6: Commit**

`git add -A`, then `git commit -m "chore: project skeleton, config, errors, db, app factory"`. The first commit also includes `spec.md`.

---

### Task 2: Input validation and short codes (pure functions)

**Files:**
- Create: `app/validation.py`, `app/codes.py`
- Test: `tests/test_validation.py`

**Interfaces:**
- Consumes: `errors.ApiError`
- Produces:
  - `validation.normalize_email(raw: object) -> str` trims and lowercases. Raises `ApiError(422, "invalid_email", ...)` if the value isn't a str, doesn't match `^[^@\s]+@[^@\s]+\.[^@\s]+$`, or is longer than 254 characters.
  - `validation.check_password(raw: object) -> str` raises `ApiError(422, "weak_password", ...)` if the value isn't a str or has fewer than 8 characters.
  - `validation.validate_long_url(raw: object, base_url: str) -> str` returns the trimmed URL, or raises `ApiError(422, "invalid_url", ...)` per spec §4.
  - `codes.CODE_LENGTH = 7`, `codes.ALPHABET` (62 chars), `codes.generate_code() -> str`, `codes.is_valid_code(code: str) -> bool`

- [ ] **Step 1: Write failing tests in `tests/test_validation.py`**

Use one parametrized test per function. Valid inputs must return the shown value, and invalid inputs must raise `ApiError` with the shown `code`.

| Function | Input | Expected |
|---|---|---|
| normalize_email | `"  A@X.com "` | `"a@x.com"` |
| normalize_email | `"no-at"`, `"a@b"`, `""`, `None`, `123`, `"a b@x.com"` | `invalid_email` |
| check_password | `"12345678"` | returned unchanged |
| check_password | `"1234567"`, `None`, `12345678` | `weak_password` |
| validate_long_url (base `http://localhost:8000`) | `" https://example.com/a?b=1 "` | `"https://example.com/a?b=1"` |
| validate_long_url | `"HTTPS://Example.com"` | accepted (Review Focus 3) |
| validate_long_url | `"https://e.com/" + "a"*(2048-len("https://e.com/"))` (exactly 2048) | accepted |
| validate_long_url | the 2049-character version, `""`, `"   "`, `None`, `42`, `"javascript:alert(1)"`, `"ftp://x.com"`, `"https://"`, `"https://exa mple.com"`, `"http://localhost:8000/abc"`, `"http://LOCALHOST:9999/x"` | `invalid_url` |
| generate_code | called 1000 times | each value passes `is_valid_code`; more than 990 distinct |
| is_valid_code | `"abcDEF1"` | True |
| is_valid_code | `"abc"`, `"abcdefgh"`, `"abc-ef1"`, `"urls"` | False |

- [ ] **Step 2: Run and confirm they fail**

Run: `python -m pytest tests/test_validation.py -v`. Expected: FAIL (ImportError).

- [ ] **Step 3: Implement**

`validate_long_url` does these checks in order:
1. The value must be a str. Trim it.
2. Length must be between 1 and 2048.
3. It must not contain any whitespace character.
4. `urllib.parse.urlsplit`: the scheme, lowercased, must be `http` or `https`, and `.hostname` must not be empty.
5. `.hostname` must not equal `urlsplit(base_url).hostname`. `.hostname` is already lowercased, and the comparison ignores the port.

`generate_code` uses `"".join(secrets.choice(ALPHABET) for _ in range(7))`.

- [ ] **Step 4: Run and confirm they pass**

Run: `python -m pytest tests/test_validation.py -v`. Expected: all pass.

- [ ] **Step 5: Commit**

`git commit -am "feat: input validation and short code generation"` (run `git add` on the new files first).

---

### Task 3: Password hashing, JWT, register and login (R1, R2: T01–T10)

**Files:**
- Create: `app/security.py`, `app/auth.py`
- Modify: `app/factory.py` (include `auth.router`)
- Test: `tests/test_security.py`, `tests/test_auth.py`

**Interfaces:**
- Consumes: `Settings`, `ApiError`, `get_db`, `normalize_email`, `check_password`
- Produces:
  - `security.hash_password(password: str) -> str`, `security.verify_password(password: str, hashed: str) -> bool`. Both pre-hash with `base64.b64encode(hashlib.sha256(pw.encode()).digest())` before bcrypt (Review Focus 1).
  - `security.create_token(user_id: int, settings: Settings, now: float | None = None) -> str`. `now` defaults to `time.time()`.
  - `security.decode_token(token: str, settings: Settings) -> int` returns the user id. On any failure (bad signature, expired, malformed, missing `sub`, or `sub` not an integer) it raises `ApiError(401, "unauthorized", ..., headers={"WWW-Authenticate": "Bearer"})`.
  - `auth.router` (prefix `/auth`): `POST /register` returns 201 `{user_id: int, email: str}`. `POST /login` returns 200 `{access_token, token_type: "bearer", expires_in: 3600}`. The body model fields are `email: Any = None, password: Any = None`, so the validation module, not Pydantic, decides the error codes.
  - `auth.get_current_user(request: Request, db = Depends(get_db)) -> int`. It parses `Authorization`: the scheme `bearer` (case-insensitive) plus a non-empty token, then runs `decode_token`, then checks that the user row exists. Every failure raises the same 401 as `decode_token`. Used from Task 4 on.

- [ ] **Step 1: Write failing tests**

`tests/test_security.py`:
- `test_hash_roundtrip`: `verify_password("password1", hash_password("password1"))` is True; `verify_password("wrong", ...)` is False.
- `test_long_unicode_password_roundtrip`: `pw = "mậtkhẩu" * 20` (more than 72 bytes); the roundtrip returns True.
- `test_token_roundtrip`: `decode_token(create_token(7, s), s) == 7`.
- `test_expired_token_rejected`: `create_token(7, s, now=time.time() - 3601)`; `decode_token` raises `ApiError` with status 401.
- `test_tampered_token_rejected`: changing the last character of the token raises 401.

`tests/test_auth.py`:

| Test | Act | Assert |
|---|---|---|
| T01 `test_register_ok` | POST `/auth/register` `{"email":"a@x.com","password":"password1"}` | 201; `body["email"] == "a@x.com"`; `"password" not in r.text` |
| T02 `test_register_duplicate` | register twice | 2nd: 409, code `email_taken` |
| T03 `test_register_case_insensitive_duplicate` | `A@x.com`, then `a@x.com` | 2nd: 409 |
| T04 `test_register_bad_email` | `"email":"nope"` | 422 `invalid_email` |
| T05 `test_register_weak_password` | `"password":"1234567"` | 422 `weak_password` |
| T06 `test_register_concurrent_same_email` | 2 threads (`ThreadPoolExecutor`) post the same body | sorted statuses `== [201, 409]` |
| T07 `test_password_stored_hashed` | register, then read `password_hash` with `connect(settings.db_path)` | it isn't `"password1"`; it starts with `"$2"` |
| T08 `test_login_ok` | `signup`-style register and login | 200; `token_type == "bearer"`; `expires_in == 3600` |
| T09 `test_login_wrong_password` | wrong password | 401 `invalid_credentials` |
| T10 `test_login_unknown_email_same_body` | unknown email vs wrong password | both 401 and `r1.json() == r2.json()` |
| RF1 `test_register_login_long_unicode_password` | register and log in with `"mậtkhẩu"*20` | 201, then 200 |

- [ ] **Step 2: Run and confirm they fail**

Run: `python -m pytest tests/test_security.py tests/test_auth.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement `security.py` and `auth.py`, and include the router in `create_app`**

Register inserts and catches `sqlite3.IntegrityError`, which becomes 409 `email_taken`. That handles T06 without a check-then-insert race. Login never returns 422: a missing or malformed email or password returns the same 401 `invalid_credentials` as a wrong password. To get a user id in later tests, call `decode_token` on the token from `signup`'s header.

- [ ] **Step 4: Run and confirm they pass**

Run: `python -m pytest tests/test_security.py tests/test_auth.py -v`. Expected: all pass.

- [ ] **Step 5: Commit**

`git commit -m "feat: register, login, JWT auth"`

---

### Task 4: Create short URL and redirect (R3, R4, auth guard: T11–T25)

**Files:**
- Create: `app/links.py`
- Modify: `app/factory.py` (include `links.router`, then `links.redirect_router` **last**, so `/urls` and `/docs` match before `/{code}`)
- Test: `tests/test_links_create.py`

**Interfaces:**
- Consumes: `get_current_user`, `get_db`, `validate_long_url`, `generate_code`, `is_valid_code`, `ApiError`, `Settings`
- Produces:
  - `links.MAX_CODE_ATTEMPTS = 5`
  - `links.insert_link(db: sqlite3.Connection, user_id: int, long_url: str) -> sqlite3.Row`. It calls the module-level `generate_code()` on each attempt, so tests can monkeypatch `app.links.generate_code`. It retries on `IntegrityError`, and after 5 failed attempts raises `ApiError(500, "code_generation_failed", ...)`.
  - `links.to_out(row: sqlite3.Row, base_url: str) -> dict` returns `{code, short_url, long_url, created_at}`.
  - `links.router`: `POST /urls` (body `{long_url: Any = None}`) returns 201 `to_out(...)`.
  - `links.redirect_router`: `GET /{code}` returns `RedirectResponse(long_url, status_code=302)`. If `not is_valid_code(code)`, it returns 404 `not_found` before any DB query. An unknown code also returns 404.

- [ ] **Step 1: Write failing tests in `tests/test_links_create.py`**

`h = signup(client)` gives the auth headers.

| Test | Act | Assert |
|---|---|---|
| T11 `test_create_requires_token` | POST `/urls` with no header | 401 `unauthorized`; `r.headers["WWW-Authenticate"] == "Bearer"` |
| T12 `test_tampered_token` | header with the token's last char changed | 401 |
| T13 `test_expired_token` | `create_token(uid, settings, now=time.time()-3601)` | 401 |
| RF4 `test_bad_auth_headers` | parametrize: `"Basic abc"`, `"Bearer"`, `"Bearer "`, a valid token for `user_id=999`, a token signed with `sub="abc"` (built with `jwt.encode`) | 401 each |
| T14 `test_create_ok` | POST `{"long_url":"https://example.com"}` | 201; `is_valid_code(code)`; `short_url == "http://localhost:8000/" + code`; `long_url` echoed |
| T15 `test_same_url_twice_new_codes` | create twice | both 201, codes differ |
| T16 `test_url_trimmed` | `"  https://example.com  "` | `long_url == "https://example.com"` |
| T17 `test_missing_or_empty_url` | parametrize body: `{}`, `{"long_url": ""}`, `{"long_url": 5}` | 422 `invalid_url` |
| T18 `test_bad_scheme` | `javascript:alert(1)`, `ftp://x.com` | 422 `invalid_url` |
| T19 `test_url_length_limit` | 2048 chars vs 2049 chars | 201 / 422 |
| T20 `test_self_url_rejected` | `http://localhost:8000/abcdefg` | 422 `invalid_url` |
| T21 `test_collision_retries` | monkeypatch `app.links.generate_code` to return from `iter(["AAAAAAA", "AAAAAAA", "BBBBBBB"])`; create twice | 2nd create is 201 with code `BBBBBBB` |
| T22 `test_collision_gives_up` | create one link with the patched code `AAAAAAA`, then patch it to always return `AAAAAAA` while counting calls | 500 `code_generation_failed`; the generator was called exactly 5 times on the 2nd create |
| T23 `test_redirect_ok` | create, then GET `/{code}` with no auth header | 302; `Location == "https://example.com"` |
| T24 `test_redirect_unknown` | GET `/ZZZZZZZ` | 404 `not_found` |
| T25 `test_redirect_malformed` | GET `/abc`, `/abcdefgh`, `/abc-ef1` | 404 |
| RF2 `test_body_not_object` | POST `/urls` with `content="[]"`, `content="hello"`, and an empty body, plus the JSON header | 422 `invalid_request` each |

- [ ] **Step 2: Run and confirm they fail**

Run: `python -m pytest tests/test_links_create.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement `links.py` (create and redirect only) and register both routers in `create_app`**

- [ ] **Step 4: Run all tests**

Run: `python -m pytest -v`. Expected: all pass, and the earlier tasks still pass. `/docs` must still return 200, which confirms the router order.

- [ ] **Step 5: Commit**

`git commit -m "feat: create short URL and redirect"`

---

### Task 5: List, view, update, delete own links (R5–R7: T26–T41)

**Files:**
- Modify: `app/links.py`
- Test: `tests/test_links_manage.py`

**Interfaces:**
- Consumes: Task 4's `to_out`, `get_current_user`, `validate_long_url`, `is_valid_code`
- Produces:
  - `links.get_owned_link(db, code: str, user_id: int) -> sqlite3.Row`. It raises 404 `not_found` if the code is malformed or missing, and 403 `forbidden` if `row["user_id"] != user_id`.
  - Routes on `links.router`:
    - `GET /urls?limit=20&offset=0` takes `limit: int = Query(20, ge=1, le=100)` and `offset: int = Query(0, ge=0)`, so bad values go through Task 1's handler and become `invalid_param`. It returns `{items: [to_out...], limit, offset, total}`, ordered by `id DESC`.
    - `GET /urls/{code}` returns 200 `to_out`.
    - `PUT /urls/{code}` with body `{long_url}` returns 200 `to_out`. The code is unchanged, and `long_url` is validated **before** the update.
    - `DELETE /urls/{code}` returns 204 with an empty body.

- [ ] **Step 1: Write failing tests in `tests/test_links_manage.py`**

`a = signup(client, "a@x.com")`, `b = signup(client, "b@x.com")`.

| Test | Assert |
|---|---|
| T26 `test_redirect_after_delete_404` | delete returns 204, then GET `/{code}` returns 404 |
| T27 `test_redirect_after_update` | PUT `https://new.com`, then GET `/{code}`: 302, `Location == "https://new.com"` |
| T28 `test_list_only_own` | A creates 2 links, B creates 1: A's list has `total == 2` and only A's codes; B's has `total == 1` |
| T29 `test_list_empty` | `{"items": [], "limit": 20, "offset": 0, "total": 0}` |
| T30 `test_list_pagination_newest_first` | create 5 links (c1..c5); `?limit=2&offset=2` returns codes `[c3, c2]`, `total == 5` |
| T31 `test_list_bad_params` | parametrize `limit=0`, `limit=101`, `offset=-1`, and `limit=abc` (RF5): 422 `invalid_param` |
| T32 `test_view_own` | 200, same `code` and `long_url` |
| T33 `test_view_other_users` | B views A's code: 403 `forbidden` |
| T34 `test_view_unknown` | `/urls/ZZZZZZZ`: 404 |
| T35 `test_update_ok` | 200, same code, `long_url == "https://new.com"` |
| T36 `test_update_invalid_unchanged` | PUT `ftp://x`: 422 `invalid_url`; GET still shows the old URL |
| T37 `test_update_other_users_unchanged` | B PUTs A's code: 403; A's GET still shows the old URL |
| T38 `test_update_unknown` | 404 |
| T39 `test_delete_own` | 204, empty body; then GET `/urls/{code}` returns 404 |
| T40 `test_delete_other_users` | B deletes A's code: 403; GET `/{code}` still returns 302 |
| T41 `test_delete_twice` | 2nd delete: 404 |

- [ ] **Step 2: Run and confirm they fail**

Run: `python -m pytest tests/test_links_manage.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement the four routes and `get_owned_link` in `links.py`**

Declare `GET /urls` before `GET /urls/{code}`.

- [ ] **Step 4: Run all tests**

Run: `python -m pytest -v`. Expected: all pass.

- [ ] **Step 5: Commit**

`git commit -m "feat: list, view, update, delete own links"`

---

### Task 6: Rate limiting (R8: T42–T45)

**Files:**
- Create: `app/ratelimit.py`
- Modify: `app/factory.py` (set `app.state.limiter = FixedWindowLimiter(clock)`), `app/auth.py` and `app/links.py` (add dependencies)
- Test: `tests/test_ratelimit.py`

**Interfaces:**
- Consumes: `app.state.clock`, `Settings.rate_*`, `get_current_user`, `ApiError`
- Produces:
  - `ratelimit.FixedWindowLimiter(clock: Callable[[], float], window_seconds: int = 60)`
  - `FixedWindowLimiter.hit(key: str, limit: int) -> int | None` returns `None` if the request is allowed. Otherwise it returns the Retry-After value: `max(1, ceil(window_end - now))`. The window id is `int(now // window_seconds)`. It stores `{key: (window_id, count)}`, and an entry from an old window counts as a reset. It's guarded by a `threading.Lock`.
  - `ratelimit.limit_by_ip(scope: str, setting: str)` returns a dependency. The key is `f"{scope}:{request.client.host}"` and the limit is `getattr(settings, setting)`. On exceeding the limit it raises `ApiError(429, "rate_limited", ..., headers={"Retry-After": str(n)})`.
  - `ratelimit.limit_by_user` is a dependency that depends on `get_current_user`. The key is `f"user:{user_id}"` and the limit is `rate_user_per_min`. It returns the `user_id`, so routes can use it in place of `get_current_user`.
- Wiring:
  - Register and login share `limit_by_ip("auth", "rate_auth_per_min")`.
  - The redirect uses `limit_by_ip("redirect", "rate_redirect_per_min")`.
  - Every `/urls` route uses `limit_by_user`. Auth runs first, so an unauthenticated request gets 401 and isn't counted.

- [ ] **Step 1: Write failing tests in `tests/test_ratelimit.py`**

Unit tests (with a local FakeClock):
- `test_allows_up_to_limit`: 3 `hit("k", 3)` calls return `None`; the 4th returns an int ≥ 1.
- `test_keys_independent`: once `"a"` is over its limit, `hit("b", 3)` is still `None`.
- `test_retry_after_value`: the clock starts at `1_000_020.0` (20 s into a window); when over the limit it returns `40`.

API tests (with the `client` and `clock` fixtures):

| Test | Act | Assert |
|---|---|---|
| T42 `test_login_rate_limited_by_ip` | 10 POST `/auth/login` with any body, then an 11th | first 10 aren't 429; 11th is 429 `rate_limited` with an integer `Retry-After` header |
| T43 `test_user_rate_limited` | `h = signup(client)`; 60 GET `/urls`, then a 61st | 60 × 200, then 429 |
| T44 `test_other_user_not_affected` | sign up A and B first; exhaust A's limit | A gets 429, B gets 200 on GET `/urls` |
| T45 `test_limit_resets_after_window` | after T43's state, `clock.advance(60)` | GET `/urls` returns 200 |
| `test_redirect_rate_limited` | build the app with `Settings(..., rate_redirect_per_min=3)`; 3 GETs on a link, then a 4th | 302 × 3, then 429 |

- [ ] **Step 2: Run and confirm they fail**

Run: `python -m pytest tests/test_ratelimit.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement `ratelimit.py` and wire the dependencies**

- [ ] **Step 4: Run all tests**

Run: `python -m pytest -v`. Expected: all pass. No earlier test makes more than 10 auth calls or 60 user calls in one app, so none should hit the limits.

- [ ] **Step 5: Commit**

`git commit -m "feat: fixed-window rate limiting"`

---

### Task 7: README, smoke test, Definition of Done check

**Files:**
- Create: `README.md`, `scripts/smoke.py`

**Interfaces:**
- `scripts/smoke.py`: run as `python scripts/smoke.py [base_url]` (default `http://localhost:8000`). It uses `httpx` to run the 5 manual smoke steps from spec §5 against a running server, with a unique email per run (`smoke-<timestamp>@x.com`). It prints `PASS <step>` for each step, exits 0 if all pass, and exits non-zero on the first failure.

- [ ] **Step 1: Write `README.md`**

Sections: what the project is (one line plus a link to `spec.md`); setup (venv, `pip install -r requirements.txt`); run (`$env:JWT_SECRET = "dev-secret"; uvicorn app.main:app`, then open `http://localhost:8000/docs`); tests (`python -m pytest`); smoke test (`python scripts/smoke.py`); and a table of env vars with their defaults.

- [ ] **Step 2: Write `scripts/smoke.py`**

- [ ] **Step 3: Verify the Definition of Done**

- `python -m pytest -v`: every test passes (T01–T45 plus the extra tests) in under 30 s.
- With `JWT_SECRET` unset, `uvicorn app.main:app` exits with `JWT_SECRET is required`.
- With `$env:JWT_SECRET="dev-secret"; uvicorn app.main:app` running in the background, `http://localhost:8000/docs` returns 200, and `python scripts/smoke.py` prints 5 `PASS` lines and exits 0.
- `grep -ri "secret" app/` finds no hard-coded secret values.

- [ ] **Step 4: Commit**

`git commit -m "docs: README and smoke test script"`

---

## Execution

The user chose **subagent-driven** execution (superpowers:subagent-driven-development): a fresh implementer subagent per task, a reviewer after each task, and a whole-branch review at the end. Before Task 1, copy this plan to `docs/superpowers/plans/2026-12-02-url-shortener.md` in the project and commit it with Task 1.

## Spec Coverage Check

| Spec | Task |
|---|---|
| R1, R2 / T01–T10 | 3 |
| Auth guard T11–T13 | 4 |
| R3, R4 / T14–T25 | 4 |
| T26, T27 (redirect after update/delete) | 5 |
| R5–R7 / T28–T41 | 5 |
| R8 / T42–T45 | 6 |
| Error format, config, `JWT_SECRET` required | 1 |
| DoD 1–7, smoke test | 7 (DoD 7: fresh temp DB per test via the `settings(tmp_path)` fixture) |
| Interview notes (§7) | not built (by design) |
