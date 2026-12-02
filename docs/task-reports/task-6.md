# Task 6: Rate limiting

**Status:** ✅ Approved · **Commits:** `c3fcf46` feat: fixed-window rate limiting · **Tests after this task:** 107 passing

## What was built
- `FixedWindowLimiter`: an in-memory counter per key in 60-second windows. It is guarded by a lock. Over the limit it returns the Retry-After seconds.
- `limit_by_ip(scope, setting)`: a per-IP dependency. The limit is read from Settings.
- `limit_by_user`: a per-user dependency that wraps `get_current_user`. Unauthenticated requests get 401 and are not counted.
- Wiring, with the spec §4 defaults:
  - `/auth/register` and `/auth/login` share one per-IP bucket (10 per minute).
  - The redirect `GET /{code}` has a per-IP limit (600 per minute).
  - Every `/urls` route has a per-user limit (60 per minute).
- Over the limit gives 429 `rate_limited` with an integer `Retry-After` header.

## Spec coverage
| Spec item | Where in code | Test(s) |
|---|---|---|
| R8 / T42 11th login from one IP gives 429 with `Retry-After` | [app/ratelimit.py:43](../../app/ratelimit.py#L43), [app/factory.py:23](../../app/factory.py#L23) | [test_login_rate_limited_by_ip](../../tests/test_ratelimit.py#L34) |
| R8 / T43 61st authenticated request gives 429 | [app/ratelimit.py:56](../../app/ratelimit.py#L56) | [test_user_rate_limited](../../tests/test_ratelimit.py#L44) |
| T44 user B is not affected by user A | [app/ratelimit.py:58](../../app/ratelimit.py#L58) (key `user:<id>`) | [test_other_user_not_affected](../../tests/test_ratelimit.py#L52) |
| T45 limit resets after the window (fake clock) | [app/ratelimit.py:30](../../app/ratelimit.py#L30) | [test_limit_resets_after_window](../../tests/test_ratelimit.py#L62) |
| R8 redirect limited per IP | [app/links.py:132](../../app/links.py#L132) | [test_redirect_rate_limited](../../tests/test_ratelimit.py#L71) |
| §4 error table: 429 `rate_limited` + `Retry-After` | [app/ratelimit.py:43](../../app/ratelimit.py#L43) | T42 test (checks the header is an integer ≥ 1) |
| Limiter unit behaviour | [app/ratelimit.py:24](../../app/ratelimit.py#L24) | [test_allows_up_to_limit](../../tests/test_ratelimit.py#L11), [test_keys_independent](../../tests/test_ratelimit.py#L18), [test_retry_after_value](../../tests/test_ratelimit.py#L26) |

## Read the code in this order
1. [app/ratelimit.py:16](../../app/ratelimit.py#L16) `FixedWindowLimiter.hit`: the window id, the reset of an old entry, and the Retry-After formula.
2. [app/ratelimit.py:39](../../app/ratelimit.py#L39) `_check`: turns a number into the 429 `ApiError` with the header.
3. [app/ratelimit.py:46](../../app/ratelimit.py#L46) `limit_by_ip` and [app/ratelimit.py:56](../../app/ratelimit.py#L56) `limit_by_user`: the key shape and the order (auth before counting).
4. [app/factory.py:19](../../app/factory.py#L19) the limiter on `app.state`, and [app/factory.py:23](../../app/factory.py#L23) the auth limit on the router.
5. [app/links.py:55](../../app/links.py#L55) and [app/links.py:132](../../app/links.py#L132): how the dependencies replace `get_current_user` and guard the redirect.
6. [tests/test_ratelimit.py](../../tests/test_ratelimit.py): the fake clock is what makes T45 fast.

## Key decisions (and why)
- **Ruling: the auth limit is attached in `factory.py`, not in `auth.py`.** `ratelimit` imports `get_current_user` from `auth`, so `auth` cannot import `ratelimit` (circular import). The limit is passed as `dependencies=[...]` on `include_router` ([app/factory.py:23](../../app/factory.py#L23)). Behaviour is the same. Register and login share one `auth:<ip>` bucket. It covers only `/auth/register` and `/auth/login`, because those are the only routes on that router. The cost if wrong is a minor move of code.
- **Ruling: the plan's test clock value was corrected.** The plan used `1_000_020.0` for "20 s into a window, Retry-After 40". That value is exactly on a window boundary (`1_000_020 / 60 = 16667`), so the answer would be 60. The test uses `999_980.0` (`% 60 == 20`) and keeps the expected 40 ([tests/test_ratelimit.py:28](../../tests/test_ratelimit.py#L28)). The test's intent is unchanged.
- **Fixed window, in memory, per process** ([app/ratelimit.py:17](../../app/ratelimit.py#L17)). Simple and matches spec §4. Spec §7 lists the production alternative.
- **Retry-After is `max(1, ceil(window_end - now))`** ([app/ratelimit.py:36](../../app/ratelimit.py#L36)), so it is always an integer of at least 1.
- **Limit by user runs after auth**, so a bad token gets 401 and does not use up quota.
- **An injected clock** (`app.state.limiter = FixedWindowLimiter(clock)`) lets tests move time with `clock.advance(60)`. JWTs use wall-clock time, not this clock (a ruling from earlier in `progress.md`).

## Automated review result
**Verdict:** Approved, review clean (implementer status was DONE_WITH_CONCERNS: the two rulings above). Minors deferred to final review:
- `_buckets` is never pruned, so keys for old windows and one-off IPs stay in memory.
- No test that a 401 does not consume quota.
- No test that register and login share the same bucket.
- Import order in `app/links.py`.
- The redirect's `_: None` parameter style.

The implementer also noted: the first commit had a broken test line from a `sed` edit, so they amended it, and the final commit is clean. The 107 count is from their report.

## Verify it yourself
```
.venv\Scripts\python.exe -m pytest tests/test_ratelimit.py -v
.venv\Scripts\python.exe -m pytest -q
git show c3fcf46 --stat
```
Manual check: run the app and send 11 quick `POST /auth/login` requests with `curl -i`. The 11th should give 429 with a `Retry-After` header.

## Your review checklist
- [app/ratelimit.py:36](../../app/ratelimit.py#L36): is the Retry-After arithmetic right at the edges of a window?
- [app/ratelimit.py:27](../../app/ratelimit.py#L27): a fixed window allows a burst of up to 2x the limit across a window boundary (limit at the end of one window, limit again at the start of the next). Is that acceptable here?
- [app/ratelimit.py:21](../../app/ratelimit.py#L21): `_buckets` only grows. How many keys can an attacker create, and how would you prune stale ones (drop old window ids on a timer, or use TTLs)?
- [app/ratelimit.py:50](../../app/ratelimit.py#L50): the key is `request.client.host`. What does this give you behind a reverse proxy or load balancer, and how would you get the real client IP safely?
- [app/factory.py:23](../../app/factory.py#L23): is it fine that the auth limit lives in the factory? What would you do to have all the limits in one place?
- Interview question: what changes in production? Think about a shared store such as Redis (limits must hold across several app processes), an atomic `INCR` with `EXPIRE` or a Lua script, sliding window versus token bucket (burst behaviour and memory per key), pruning stale keys through TTLs, and what to do if Redis is down (fail open or fail closed). See spec §7.
