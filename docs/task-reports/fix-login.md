# Fix: login no longer applies password policy

**Status:** ✅ Approved (review clean) · **Commits:** `829778d` fix: login no longer applies password policy · **Tests after this fix:** 99 passing

## What was built
- A bug fix you found and approved. `login()` used to call `check_password`, the minimum-length policy. If the minimum were ever raised, existing users with valid shorter passwords would be locked out.
- Login now treats the email as before (`normalize_email`, any failure gives 401). The password only has to be a non-empty `str`, otherwise 401 `invalid_credentials`.
- Register is unchanged. It still runs `normalize_email` and `check_password`, so the policy now lives only where a password is created.
- Login still never returns 422 for bad email or password values. Unknown email, wrong password and malformed input all give the same 401 body.
- One new test proves it by raising the minimum length after a user has registered.

## Spec coverage
| Spec item | Where in code | Test(s) |
|---|---|---|
| R2 login (policy-free password check) | [app/auth.py:50](../../app/auth.py#L50) | [test_login_ignores_current_password_policy](../../tests/test_auth.py#L112) |
| Register still applies the policy (R1) | [app/auth.py:26](../../app/auth.py#L26), [app/validation.py:25](../../app/validation.py#L25) | same test (the 422 `weak_password` assertion) |
| Login malformed input stays 401, never 422 | [app/auth.py:49](../../app/auth.py#L49), [app/auth.py:52](../../app/auth.py#L52) | [test_login_malformed_input_is_401_not_422](../../tests/test_auth.py#L97) (existing) |
| Wrong password and unknown email give the same 401 | [app/auth.py:55](../../app/auth.py#L55) | [test_login_wrong_password](../../tests/test_auth.py#L80), [test_login_unknown_email_same_body](../../tests/test_auth.py#L88) (existing) |

This is a follow-up to Task 3, so it adds no new spec item or T-number.

## Read the code in this order
1. [app/auth.py:44](../../app/auth.py#L44) `login`: the comment at line 50 and the non-empty `str` check at line 52. There is no `check_password` call any more.
2. [app/auth.py:26](../../app/auth.py#L26) `register`: still calls `check_password`.
3. [app/validation.py:9](../../app/validation.py#L9) `MIN_PASSWORD_LEN`: the constant the test patches.
4. [tests/test_auth.py:112](../../tests/test_auth.py#L112) the new test.

## Key decisions (and why)
- **Policy at creation, not at use.** A password policy describes what you may choose today. It says nothing about the passwords that already exist, so login must not enforce it.
- **The test patches `MIN_PASSWORD_LEN` to 12.** The brief suggested adding a constant if one was missing. It already existed in `app/validation.py`, so `app/validation.py` is unchanged.
- **The test checks that the patch worked.** After patching, it registers a second user with a 9-character password and expects 422 `weak_password`. Only then does it expect the first user's login to give 200. Without that step the test could pass for the wrong reason.
- **An empty password returns 401 before the DB lookup** ([app/auth.py:52](../../app/auth.py#L52)). It also stays 401, never 422, as the spec says for login.

## Automated review result
**Verdict:** Approved, review clean. Minor deferred to final review:
- No direct test for logging in with an empty-string password. The code path exists at [app/auth.py:52](../../app/auth.py#L52).

The implementer also reported that RED failed with `assert 401 == 200` on the login after the patch, and GREEN passed. Git warned about LF to CRLF in `tests/test_auth.py`, which is only a line-ending note.

## Verify it yourself
```
.venv\Scripts\python.exe -m pytest tests/test_auth.py -v
.venv\Scripts\python.exe -m pytest -q
git show 829778d --stat
```
Manual check: in `app/auth.py`, temporarily put `check_password(body.password)` back into `login`. `test_login_ignores_current_password_policy` should then fail with `401 == 200`.

## Your review checklist
- [app/auth.py:50](../../app/auth.py#L50): do you agree the policy belongs at register only? Can you explain this in one sentence for an interview?
- [app/auth.py:52](../../app/auth.py#L52): login accepts any non-empty string. Is it a problem that a very long password is not rejected? What would you cap, and where (think of hashing cost and denial of service)?
- [tests/test_auth.py:115](../../tests/test_auth.py#L115): the test patches a module constant. Is that robust? What would break if `check_password` copied the value at import time?
- [app/auth.py:55](../../app/auth.py#L55): unknown email and wrong password give the same 401. Is there still a timing difference (no hash is computed for an unknown email)?
