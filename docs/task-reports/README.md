# Task reports: URL shortener prototype

One short review report per completed task. Each takes about 2 minutes to scan. Spec: [spec.md](../../spec.md).

| Task | Status | Commits | Tests after task | Report |
|---|---|---|---|---|
| 1. Skeleton, config, errors, DB, app factory | ✅ Approved | `6207cb6`, `0542886` | 5 passing | [task-1.md](task-1.md) |
| 2. Input validation and short codes | ✅ Approved | `2aa975a` | 38 passing | [task-2.md](task-2.md) |
| 3. Password hashing, JWT, register and login (R1, R2) | ✅ Approved (follow-up fix `829778d` is committed; own report later) | `428654f` | 55 passing | [task-3.md](task-3.md) |
| 4. Create short URL and redirect (R3, R4) | ✅ Approved | `ad22d40` | 79 passing | [task-4.md](task-4.md) |
| 5. List, view, update, delete own links (R5–R7) | ✅ Approved | `a2dadf5` | 98 passing | [task-5.md](task-5.md) |

Not yet reported: the Task 3 follow-up fix ("login no longer applies password policy", commit `829778d`, 99 tests passing per its report), and the later tasks for rate limiting (R8, T42–T45) and the README.

Test counts come from each task's implementer report.
