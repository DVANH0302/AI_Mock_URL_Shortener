# Task 8: Simple web UI

**Status:** ✅ Approved · **Commits:** `9f3cd1a` feat: simple web UI showing all features (range `8aff370..9f3cd1a`) · **Tests after this task:** 110 passing

This task was an extra you asked for, so it is not in [spec.md](../../spec.md). It adds a demo page so you can show the features in a browser and not only in Swagger. No API behaviour changed.

## How to try it
```powershell
cd C:\Code\ai-system-design\mock_interview
.\.venv\Scripts\Activate.ps1
$env:JWT_SECRET = "dev-secret"
uvicorn app.main:app
```
Then open http://localhost:8000/ . Stop the server with Ctrl+C in that terminal (see the incident note below for why).

**Nothing here was tested in a real browser.** The implementer did automated fetches (`/`, `/static/app.js`, `/static/style.css`, an unknown code) and a read of `app.js`. The click-through below is the first browser test, and you are the tester. If something does not match the "What you should see" column, that is a real finding.

## Feature walkthrough
| Spec | What to click | What you should see |
|---|---|---|
| R1 register | Type a new email and an 8+ character password, click **Register** | You are logged in at once: "Signed in as <email>" and an empty "My links" table with "No links yet." ([app.js:56](../../app/static/app.js#L56) registers, then logs in) |
| R1 error | Register the same email again | "email is already registered" (the API's 409 message) |
| R2 login | After **Log out**, enter the same credentials and click **Log in** | The links screen. The token is in `sessionStorage` ([app.js:47](../../app/static/app.js#L47)) |
| R2 error | Log in with a wrong password (use 8+ characters, see the deferred minor below) | "invalid email or password" |
| R2 logout | Click **Log out** | The login form again, and the token is gone ([app.js:62](../../app/static/app.js#L62)) |
| R3 create | Paste `https://example.com/long/path`, click **Shorten** | A result line with the short URL plus **Copy** and **Open**, and a new row in the table ([app.js:72](../../app/static/app.js#L72)) |
| R3 error | Type `ftp://x` and click **Shorten** | "long_url must be an http(s) URL with a host" |
| R4 redirect | Click the short URL in a row, or **Open** | A new tab. The server answers 302 and the browser lands on the long URL |
| R5 list/view | Look at "My links" | One row per link: short URL, long URL, created time, and Copy, Edit and Delete ([app.js:84](../../app/static/app.js#L84) loads `GET /urls?limit=100`) |
| R6 update | Click **Edit**, change the URL, click **Save** | The row shows the new long URL and the same short code. **Cancel** reloads the list unchanged |
| R6 error | Edit to `ftp://x` and Save | The same invalid-URL message as above |
| R7 delete | Click **Delete**, confirm the dialog | The row disappears. Then open the old short URL (copy it first): the tab shows a 404 JSON body, "short link not found" |
| R8 rate limit | Click **Shorten** many times quickly | After the limit, "Too many requests, try again in N s" ([app.js:24](../../app/static/app.js#L24)). See the note on the limit below |
| 401 handling | In DevTools, edit or delete the `token` key in session storage, then click anything | The login form with "Session expired" ([app.js:29](../../app/static/app.js#L29)). Note: this only fires if a token is still held, so corrupt the token and do not delete it |

Note on the 429: the per-user limit defaults to 60 requests a minute (`RATE_USER_PER_MIN`, [app/config.py:16](../../app/config.py#L16)). Each Shorten click sends two requests (`POST /urls`, then `GET /urls` to refresh the table), so I expect the message after roughly 30 clicks inside one minute. This is my reading of the code, not something I saw. To hit it sooner, start the server with `$env:RATE_USER_PER_MIN = "5"`. The Register and Log in buttons have their own per-IP limit of 10 a minute (`RATE_AUTH_PER_MIN`), and the same 429 message appears there.

## What was built
- Three static files in `app/static/`: [index.html](../../app/static/index.html), [app.js](../../app/static/app.js), [style.css](../../app/static/style.css). Plain HTML, CSS and vanilla JS, no build step.
- [app/factory.py:31](../../app/factory.py#L31) serves `GET /` as a `FileResponse` (hidden from `/docs`), and [app/factory.py:32](../../app/factory.py#L32) mounts `/static`. Both come before the catch-all redirect router at [app/factory.py:33](../../app/factory.py#L33). `/` needs no login and has no rate limit.
- [tests/test_ui.py](../../tests/test_ui.py): 3 tests. `/` returns HTML with a `<form`, `/static/app.js` returns 200, and `/{code}` still returns 302 with the mount in place.
- A "Web UI" section in the root [README.md](../../README.md#L41).
- The "Demo tips" note ([index.html:52](../../app/static/index.html#L52)) lists the three demo moves: an invalid URL, many clicks, delete then open.
- The README smoke-script wording is fixed, which closes the Task 7 minor.

## Read the code in this order
1. [app/factory.py:29](../../app/factory.py#L29): the lines that serve the page, and the comment on ordering.
2. [app/static/app.js:17](../../app/static/app.js#L17) `api`: the one wrapper for every call. It adds the Bearer token and turns 429, 401 and `error.message` into messages.
3. [app/static/app.js:93](../../app/static/app.js#L93) `renderRow`: how a table row is built, and where user data enters the page.
4. [app/static/app.js:118](../../app/static/app.js#L118) `startEdit` and [app.js:139](../../app/static/app.js#L139) `remove`: edit in place and confirm-then-delete.
5. [app/static/app.js:165](../../app/static/app.js#L165) `init`: wiring, and session restore on page load.
6. [tests/test_ui.py:18](../../tests/test_ui.py#L18): the regression guard for the route ordering.

## Key decisions (and why)
- **Plain HTML and vanilla JS.** No npm, no build, nothing to install. The cost is hand-built DOM code, which is fine for a demo.
- **`textContent` for all user data.** The short URL, long URL, email and error messages all go through `textContent` ([app.js:98](../../app/static/app.js#L98), [app.js:74](../../app/static/app.js#L74)), or through `.href` and `.value`. The review found no XSS path. The one `innerHTML` is `body.innerHTML = ""` at [app.js:87](../../app/static/app.js#L87), which clears the table and uses no data.
- **Token in `sessionStorage`.** It is cleared when the tab closes, as the brief asked.
- **Static mount before `/{code}`.** See the checklist.
- **Same origin.** The page calls the API with relative paths, so there is no CORS setup.

## Automated review result
**Verdict:** Approved, review clean (implementer status was DONE_WITH_CONCERNS: no real-browser run, and the incident below). Minors deferred:
- The redirect UI test does not assert the `Location` header ([tests/test_ui.py:22](../../tests/test_ui.py#L22) checks only the 302).
- `minlength="8"` on the shared login/register form ([index.html:19](../../app/static/index.html#L19)) blocks a short-password login in the browser. This contradicts the login fix ([fix-login.md](fix-login.md)), where login no longer applies the password policy. The API accepts it, but the browser never sends it.
- There is no Enter-to-save in the edit input.

The 110 count and the HTTP checks are from the implementer's report. The suite was not re-run for this report.

## Incident note: `taskkill /IM python.exe`
The implementer stopped its test server with `taskkill /IM python.exe`. That kills **every** Python process on the machine, not only uvicorn. The controller recorded it and told you. If another Python program (a notebook, another server, a script) stopped around this task, this is why. The implementer saw no visible damage. For your own runs, stop uvicorn with Ctrl+C, or `Stop-Process -Id <pid>` for a specific process.

## Verify it yourself
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_ui.py -v
.\.venv\Scripts\python.exe -m pytest -q
git show 9f3cd1a --stat
```
Expect 3 passed and then 110 passed. With the server running, also try http://localhost:8000/static/app.js (JS text) and http://localhost:8000/zzzzzzz (a 404 JSON body, so the catch-all still works).

## Your review checklist
- [app.js:98](../../app/static/app.js#L98): why `textContent` and not `innerHTML`? Imagine a long URL containing `<img src=x onerror=...>`. What would each choice do? The API accepts any http(s) URL without whitespace, so the stored value is attacker-controlled.
- [app/factory.py:31](../../app/factory.py#L31): why does the static mount go before the `/{code}` route? What breaks if you move line 33 up? (The brief says `/static/...` has 2+ segments so it would not match `/{code}` anyway. Check whether that is the only reason to keep the order, and what `/` would do.)
- Why `sessionStorage` and not `localStorage`? What does each cost if the page has an XSS bug or the laptop is shared? Why is a token in either one still weaker than an `HttpOnly` cookie?
- [index.html:19](../../app/static/index.html#L19): the deferred `minlength="8"` bug. Fix it for login only (drop the attribute and validate in `register()`), or leave it? Which is simpler to explain in an interview?
- The 429 needs about 30 clicks because each click is two API calls. Is a refresh after every create the right design, or should the UI add the new row locally?
- Interview question: the page lives in the same service. What changes if you put the UI on a CDN and the API on another domain (CORS, cookies, `BASE_URL`)?
