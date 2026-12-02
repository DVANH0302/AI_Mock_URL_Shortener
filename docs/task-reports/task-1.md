# Task 1: Project skeleton, config, errors, database, app factory

**Status:** ✅ Approved · **Commits:** `6207cb6` chore: project skeleton, config, errors, db, app factory; `0542886` docs: add verification comments to skeleton · **Tests after this task:** 5 passing

## What was built
- A runnable FastAPI app made by `create_app(settings, clock)`, with `/docs` working and an entry point for `uvicorn app.main:app`.
- Settings loaded from env vars with defaults. `JWT_SECRET` is required, and startup fails fast without it.
- One error format for every non-2xx response: `{"error": {"code", "message"}}`, including unknown paths and framework validation errors.
- A SQLite schema (`users`, `urls`) with a unique `code` and an index on `user_id`. Each request gets its own connection and closes it afterwards.
- Test fixtures: a fake clock, a temp-DB `settings`, a `client`, and a `signup` helper that later tasks use.

## Spec coverage
| Spec item | Where in code | Test(s) |
|---|---|---|
| §2 Config (`BASE_URL`, `JWT_SECRET` required, `DB_PATH`) | [app/config.py:19](../../app/config.py#L19), required check at [app/config.py:22](../../app/config.py#L22) | [test_load_settings_requires_jwt_secret](../../tests/test_app.py#L19), [test_load_settings_reads_env](../../tests/test_app.py#L27) |
| §2 Error format for every non-2xx | [app/errors.py:22](../../app/errors.py#L22) (handlers for `ApiError`, validation, HTTP errors) | [test_unknown_path_uses_error_format](../../tests/test_app.py#L12) |
| §2 `code` has a UNIQUE constraint | [app/db.py:16](../../app/db.py#L16) | [test_init_db_creates_tables](../../tests/test_app.py#L33) (tables only; uniqueness is exercised by Task 4 collision tests) |
| §1 Non-functional: data survives a restart (SQLite file) | [app/db.py:25](../../app/db.py#L25) | Not directly tested. File-backed DB path only. |
| §5 DoD 1: `/docs` loads | [app/factory.py:13](../../app/factory.py#L13), [app/main.py:5](../../app/main.py#L5) | [test_docs_loads](../../tests/test_app.py#L7) |
| §5 DoD 7: fresh temp DB per test | [tests/conftest.py:28](../../tests/conftest.py#L28) | every test uses it |

## Read the code in this order
1. [app/config.py](../../app/config.py): the frozen `Settings` and `load_settings`. Look at how a missing secret fails.
2. [app/errors.py](../../app/errors.py): `ApiError` and the three handlers. Look at how query errors become `invalid_param` and body errors become `invalid_request` (line 31).
3. [app/db.py](../../app/db.py): the schema and `get_db`. Look at the foreign-keys pragma (line 29) and the connection that closes after each request.
4. [app/factory.py](../../app/factory.py): how settings, clock, DB and handlers are wired. Routers are added in later tasks.
5. [tests/conftest.py](../../tests/conftest.py): `FakeClock`, `client` and `signup`.

## Key decisions (and why)
- The clock is injected (`app.state.clock`) so the rate limiter in Task 6 can be tested with a fake clock.
- Each request opens its own SQLite connection (`check_same_thread=False`). This is simple and thread-safe for a prototype.
- Foreign keys are switched on explicitly, because SQLite ignores them by default.
- A `pytest.ini` was added in Task 2 to silence a third-party starlette/httpx deprecation warning (controller ruling: library noise, not ours).
- Setup ruling: the repo was brand new, so the work is on branch `feat/url-shortener` in the main checkout with no worktree.
- Setup ruling: `git init` and the spec commit `0037279` were done by the controller, so the implementer skipped them.
- `.superpowers/` is gitignored, so the briefs and reports are untracked.

## Automated review result
**Verdict:** Approved, review clean.
- Unclosed connection in `test_init_db_creates_tables`: fixed in Task 2. See [tests/test_app.py:36](../../tests/test_app.py#L36), which now closes the connection in a `finally`.
- Starlette/httpx `DeprecationWarning` in test output: fixed in Task 2 via [pytest.ini](../../pytest.ini).
- You reviewed Task 1 yourself and asked for no changes.

## Verify it yourself
```
.venv\Scripts\python.exe -m pytest tests/test_app.py -v
git show 6207cb6 --stat
git show 0542886 --stat
```
Manual check: `$env:JWT_SECRET="dev-secret-0123456789-0123456789"; .venv\Scripts\python.exe -m uvicorn app.main:app`, then open http://localhost:8000/docs. Clear `JWT_SECRET` and confirm startup fails with "JWT_SECRET is required".

## Your review checklist
- [app/errors.py:31](../../app/errors.py#L31): is "any error whose `loc` starts with `query` means `invalid_param`" a good enough rule? What would a bad path parameter do?
- [app/errors.py:41](../../app/errors.py#L41): unmapped HTTP errors fall back to `http_error`. Is a generic code like that acceptable under the spec's error format?
- [app/db.py:26](../../app/db.py#L26): a new connection per request with a 5-second timeout. How would you explain this choice, and what replaces it at scale (a connection pool, or Postgres)?
- [app/config.py:22](../../app/config.py#L22): `JWT_SECRET` is only checked for non-empty. Is a minimum length worth enforcing?
- [app/factory.py:18](../../app/factory.py#L18): `init_db` runs inside `create_app`. Is a side effect at app creation acceptable here?
