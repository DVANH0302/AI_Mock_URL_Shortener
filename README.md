# URL Shortener

A small FastAPI URL shortener prototype with accounts, JWT auth and rate limits. See [spec.md](spec.md) for the full spec.

## Setup

Requires Python 3.10+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # PowerShell
# source .venv/Scripts/activate   # Git Bash
pip install -r requirements.txt
```

If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or skip activation and call `.\.venv\Scripts\python.exe` directly (e.g. `.\.venv\Scripts\python.exe -m uvicorn app.main:app`).

## Run

```powershell
$env:JWT_SECRET = "dev-secret-change-me-32-characters!!"   # 32+ chars avoids a PyJWT key-length warning
uvicorn app.main:app
```

Git Bash equivalent:

```bash
export JWT_SECRET="dev-secret-change-me-32-characters!!"
uvicorn app.main:app
```

Then open http://localhost:8000/docs. The service refuses to start without `JWT_SECRET`.

## Tests

```powershell
python -m pytest
```

Each test uses its own temporary database and sets its own secret.

## Smoke test

With the server running:

```powershell
python scripts/smoke.py [base_url]
```

It registers a user, creates a link, checks the 302 and its `Location` header (without following it), updates it, then deletes it. It prints `PASS <step>` per step and exits non-zero on the first failure.

## Web UI

Start the server (see Run), then open `http://localhost:8000/`. The page lets you register, log in, shorten, open, edit and delete links, and shows API errors and rate-limit (429) messages. Open "Demo tips" and press **Demo: hit the rate limit** to fire requests until the per-user 429 appears.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `JWT_SECRET` | none (required) | Secret used to sign JWTs |
| `BASE_URL` | `http://localhost:8000` | Prefix of returned `short_url` values |
| `DB_PATH` | `app.db` | SQLite database file |
| `JWT_TTL_SECONDS` | `3600` | Token lifetime |
| `RATE_AUTH_PER_MIN` | `10` | Auth requests per IP per minute |
| `RATE_REDIRECT_PER_MIN` | `600` | Redirects per IP per minute |
| `RATE_USER_PER_MIN` | `60` | Other requests per user per minute |
