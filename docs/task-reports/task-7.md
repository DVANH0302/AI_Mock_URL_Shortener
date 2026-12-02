# Task 7: README, smoke test and Definition of Done check

**Status:** ✅ Approved · **Commits:** `74a81f6` docs: README and smoke test script · **Tests after this task:** 107 passing

## What was built
- A root [README.md](../../README.md): what the project is, setup (PowerShell and Git Bash activation), run, tests, smoke test, and a table of environment variables with defaults.
- [scripts/smoke.py](../../scripts/smoke.py): runs the 5 manual smoke steps from spec §5 against a running server with `httpx`. It uses a new email per run (`smoke-<timestamp>@x.com`), prints one `PASS` line per step and exits 1 on the first failure.
- The Definition of Done check: the implementer ran the spec §5 items against the real code (results in the table below).
- No application code changed.

## Definition of Done (spec §5)
| # | Spec §5 item | Result | Evidence |
|---|---|---|---|
| 1 | One command starts the service and `/docs` loads | ✅ Pass | Server started with `JWT_SECRET=dev-secret` and a temp `DB_PATH`. `GET /docs` returned 200. |
| 2 | One command runs all tests and all pass | ✅ Pass, but slow | `pytest -v`: `107 passed in 42.31s` (second run 44.36 s). See the time target below. |
| 3 | Every R1–R8 and every error-table row has a test | ✅ Covered by Tasks 3–6 | Not re-checked in Task 7. Each earlier report has its own spec-coverage table. |
| 4 | The manual smoke test works against the running service | ✅ Pass | `scripts/smoke.py` printed 5 of 5 `PASS` lines and exited 0. |
| 5 | README explains setup, run and tests | ✅ Pass | [README.md:5](../../README.md#L5) Setup, [README.md:14](../../README.md#L14) Run, [README.md:23](../../README.md#L23) Tests. |
| 6 | No secrets in code | ✅ Pass | Without `JWT_SECRET`, `uvicorn app.main:app` ends with `RuntimeError: JWT_SECRET is required`. The secret grep over `app/*.py` is clean: only `import secrets`, the `jwt_secret` field and environment lookups. |
| 7 | Tests are independent and use a fresh temporary database | ✅ By design from Task 1 | Not re-checked in Task 7. The plan uses a per-test `settings(tmp_path)` fixture. |

Smoke steps seen passing: register and login, create link, redirect 302, update then redirect to the new URL, delete then 404. The server was stopped afterwards, no `app.main:app` process was left, and the temp DB was removed.

## Read the code in this order
1. [scripts/smoke.py:14](../../scripts/smoke.py#L14) `BASE`: the optional base URL argument and the default.
2. [scripts/smoke.py:17](../../scripts/smoke.py#L17) `check` and [scripts/smoke.py:24](../../scripts/smoke.py#L24) `passed`: the exit-on-first-failure behaviour.
3. [scripts/smoke.py:28](../../scripts/smoke.py#L28) `main`: one comment per spec §5 step. Step 1 starts at line 33 and step 5 at line 66.
4. [scripts/smoke.py:46](../../scripts/smoke.py#L46): why the redirect path is built from the code and not from `short_url`.
5. [README.md:41](../../README.md#L41): the environment variable table. Compare it with `app/config.py`.

## Key decisions (and why)
- **Ruling: the 30 s suite-time target is plan-only.** The plan said "under 30 s", but spec §5 has no time limit, so the 42–44 s run does not fail the Definition of Done. It is parked for the final review. The recommendation is configurable bcrypt rounds, set low in tests. The cost if wrong is a slower dev loop only. The implementer saw no single slow test (the maximum was 1.66 s of setup) and suspects bcrypt hashing in per-test setup. This is a suspicion, not a measurement.
- **The smoke script does not follow `short_url`.** It uses `/{code}` on the base URL you pass ([scripts/smoke.py:46](../../scripts/smoke.py#L46)), so it still works when the server's `BASE_URL` points somewhere else.
- **Redirects are not followed** ([scripts/smoke.py:31](../../scripts/smoke.py#L31)), so the script can check the 302 and the `Location` header itself.
- **Unique email per run** (`smoke-<timestamp>@x.com`), so the script can be run again against the same database.

## Automated review result
**Verdict:** Approved, review clean (implementer status was DONE_WITH_CONCERNS: the suite time). Minors deferred:
- The smoke email has a 1 second resolution ([scripts/smoke.py:29](../../scripts/smoke.py#L29)). Two runs in the same second would collide.
- [README.md:39](../../README.md#L39) says the script "follows the redirect", but it deliberately does not. This is folded into the Task 8 dispatch.

The 107 count and the timings are from the implementer's report.

**Note:** a web UI (Task 8) is being built now, and it will update the README. Line numbers in the README links above may move after that.

## Verify it yourself
Terminal 1, start the server:
```powershell
$env:JWT_SECRET = "dev-secret"
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```
Terminal 2, run the smoke test (expect 5 `PASS` lines and exit code 0):
```powershell
.\.venv\Scripts\python.exe scripts/smoke.py
echo $LASTEXITCODE
```
Other checks:
```powershell
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:JWT_SECRET; .\.venv\Scripts\python.exe -m uvicorn app.main:app
git show 74a81f6 --stat
```
The last start should fail with `JWT_SECRET is required`. Also open http://localhost:8000/docs while the server runs.

## Your review checklist
- [scripts/smoke.py:66](../../scripts/smoke.py#L66): does step 5 (delete, then 404) prove the link is really gone, or only that this code now returns 404?
- [scripts/smoke.py:29](../../scripts/smoke.py#L29): how would you make the email collision-proof (a UUID or a random suffix)?
- [README.md:41](../../README.md#L41): are all settings in `app/config.py` in this table? Which would you most likely change in production?
- The suite takes about 43 s. Would you make bcrypt rounds configurable, or hash with a fast cost only under test? What do you risk if the test setting leaks into production?
- Interview question: what would a production smoke test or health check look like? Think about a `/healthz` endpoint, a synthetic user, running it after each deploy, and cleaning up test data.
