# Task 5: List, view, update, delete own links

**Status:** ✅ Approved · **Commits:** `a2dadf5` feat: list, view, update, delete own links · **Tests after this task:** 98 passing

## What was built
- `GET /urls`: lists only the caller's links, newest first, with `limit` (1–100, default 20) and `offset` (default 0), plus a `total` count. Bad values give 422 `invalid_param`.
- `GET /urls/{code}`: views one of your own links.
- `PUT /urls/{code}`: changes the long URL of your own link. The code stays the same, and the redirect uses the new URL.
- `DELETE /urls/{code}`: a hard delete that returns 204 with an empty body. The short URL then gives 404.
- One shared helper, `get_owned_link`, that returns 404 for a missing or malformed code and 403 for someone else's link.

## Spec coverage
| Spec item | Where in code | Test(s) |
|---|---|---|
| T26 redirect after delete gives 404 | [app/links.py:119](../../app/links.py#L119) | [test_redirect_after_delete_404](../../tests/test_links_manage.py#L21) |
| T27 redirect after update goes to the new URL | [app/links.py:103](../../app/links.py#L103) | [test_redirect_after_update](../../tests/test_links_manage.py#L28) |
| R5 / T28 list shows only own links | [app/links.py:85](../../app/links.py#L85) | [test_list_only_own](../../tests/test_links_manage.py#L37) |
| T29 empty list | [app/links.py:90](../../app/links.py#L90) | [test_list_empty](../../tests/test_links_manage.py#L47) |
| T30 pagination, newest first | [app/links.py:86](../../app/links.py#L86) (`ORDER BY id DESC`) | [test_list_pagination_newest_first](../../tests/test_links_manage.py#L53) |
| T31 bad `limit` / `offset` give 422 `invalid_param` (and RF5, `limit=abc`) | [app/links.py:79](../../app/links.py#L79), [app/errors.py:31](../../app/errors.py#L31) | [test_list_bad_params](../../tests/test_links_manage.py#L62) |
| T32 view own link | [app/links.py:93](../../app/links.py#L93) | [test_view_own](../../tests/test_links_manage.py#L69) |
| T33 view another user's link gives 403 | [app/links.py:70](../../app/links.py#L70) | [test_view_other_users](../../tests/test_links_manage.py#L78) |
| T34 view unknown code gives 404 | [app/links.py:68](../../app/links.py#L68) | [test_view_unknown](../../tests/test_links_manage.py#L86) |
| R6 / T35 update ok, same code | [app/links.py:114](../../app/links.py#L114) | [test_update_ok](../../tests/test_links_manage.py#L91) |
| T36 invalid update gives 422, link unchanged | [app/links.py:112](../../app/links.py#L112) | [test_update_invalid_unchanged](../../tests/test_links_manage.py#L100) |
| T37 update another user's link gives 403, unchanged | [app/links.py:113](../../app/links.py#L113) | [test_update_other_users_unchanged](../../tests/test_links_manage.py#L109) |
| T38 update unknown code gives 404 | [app/links.py:63](../../app/links.py#L63) | [test_update_unknown](../../tests/test_links_manage.py#L117) |
| R7 / T39 delete own link gives 204, then view gives 404 | [app/links.py:126](../../app/links.py#L126) | [test_delete_own](../../tests/test_links_manage.py#L123) |
| T40 delete another user's link gives 403, link still works | [app/links.py:125](../../app/links.py#L125) | [test_delete_other_users](../../tests/test_links_manage.py#L132) |
| T41 second delete gives 404 | [app/links.py:125](../../app/links.py#L125) | [test_delete_twice](../../tests/test_links_manage.py#L139) |

## Read the code in this order
1. [app/links.py:63](../../app/links.py#L63) `get_owned_link`: the order of the three checks (malformed, missing, not yours).
2. [app/links.py:76](../../app/links.py#L76) `list_links`: the `Query` constraints, the ownership filter, and the separate `COUNT`.
3. [app/links.py:103](../../app/links.py#L103) `update_link`: validate the URL first, then check ownership, then update.
4. [app/links.py:119](../../app/links.py#L119) `delete_link`: the hard delete and the empty 204.
5. [tests/test_links_manage.py](../../tests/test_links_manage.py): the two fixtures `a` and `b` are two logged-in users, which is what makes the 403 tests work.

## Key decisions (and why)
- **`/urls` is declared before `/urls/{code}`** ([app/links.py:75](../../app/links.py#L75)), so the static path matches first.
- **403 for another user's link, 404 for a missing one** (spec §2). A malformed code is a 404 before any DB query. The spec notes that 403 reveals that the code exists, while 404 would hide it. The prototype uses 403.
- **The PUT validates the body before checking ownership** (plan-mandated). A bad body gives 422 even for someone else's link. This means 422 beats 403 in that case.
- **`ORDER BY id DESC`** instead of by timestamp, so ordering is stable even when two links are made in the same instant.
- **`total` counts only the caller's links** (the `WHERE user_id = ?`).
- **The delete returns `Response(status_code=204)`** so the body is truly empty.

## Automated review result
**Verdict:** Approved, review clean. Minors deferred to final review:
- No test for updating a link to the same URL it already has (spec §4 says this must return 200).
- No test for a malformed code on `/urls/{code}`. The code path is shared with the unknown-code test, but a direct test is missing.
- PUT validates before ownership, so 422 beats 403. This was mandated by the plan.
- `list_links` runs the page query and the count query separately. They are not in one snapshot, so `total` can be briefly out of step with `items` under concurrent writes.

## Verify it yourself
```
.venv\Scripts\python.exe -m pytest tests/test_links_manage.py -v
.venv\Scripts\python.exe -m pytest -q
git show a2dadf5 --stat
```
Manual check (smoke test steps 4 and 5): `PUT` a new `long_url` and run `curl -i` on the short URL to see the new `Location`. Then `DELETE` it and run `curl -i` again to see 404.

## Your review checklist
- [app/links.py:112](../../app/links.py#L112): a bad body from a non-owner gets 422, not 403. Is that an information leak, or fine?
- [app/links.py:70](../../app/links.py#L70): 403 versus 404 for someone else's code. Can you argue both sides, as the spec's interview notes do?
- [app/links.py:85](../../app/links.py#L85): `LIMIT ? OFFSET ?` is slow for deep pages. How would you change the pagination for millions of links (a cursor on `id`)?
- [app/links.py:89](../../app/links.py#L89): the `COUNT(*)` runs as its own query. What could go wrong under concurrent writes, and does it matter here?
- [app/links.py:125](../../app/links.py#L125): the delete is a hard delete, so the code can be re-issued to someone else later. Is that acceptable? See the soft-delete note in spec §7.
