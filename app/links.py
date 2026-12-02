"""Link create and redirect routes (spec R3, R4)."""
import sqlite3
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.auth import get_current_user
from app.codes import generate_code, is_valid_code
from app.db import get_db
from app.errors import ApiError
from app.validation import validate_long_url

MAX_CODE_ATTEMPTS = 5

router = APIRouter()
redirect_router = APIRouter()


class CreateLink(BaseModel):
    long_url: Any = None  # Any so validate_long_url decides the error code (T17)


def insert_link(db: sqlite3.Connection, user_id: int, long_url: str) -> sqlite3.Row:
    # spec §2: retry on code collision, 5 attempts max
    for _ in range(MAX_CODE_ATTEMPTS):
        code = generate_code()
        try:
            db.execute(
                "INSERT INTO urls (code, long_url, user_id, created_at) VALUES (?, ?, ?, ?)",
                (code, long_url, user_id, datetime.now(timezone.utc).isoformat()),
            )
            db.commit()
        except sqlite3.IntegrityError:
            continue  # UNIQUE(code) collision; no check-then-insert race
        return db.execute("SELECT * FROM urls WHERE code = ?", (code,)).fetchone()
    raise ApiError(500, "code_generation_failed", "could not generate a unique code")


def to_out(row: sqlite3.Row, base_url: str) -> dict:
    return {
        "code": row["code"],
        "short_url": f"{base_url.rstrip('/')}/{row['code']}",
        "long_url": row["long_url"],
        "created_at": row["created_at"],
    }


@router.post("/urls", status_code=201)  # R3
def create_link(
    body: CreateLink,  # required (no default): empty / non-object body -> 422 invalid_request (RF2)
    request: Request,
    user_id: int = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    base_url = request.app.state.settings.base_url
    long_url = validate_long_url(body.long_url, base_url)
    return to_out(insert_link(db, user_id, long_url), base_url)


@redirect_router.get("/{code}")  # R4: 302, no login needed
def redirect(code: str, db: sqlite3.Connection = Depends(get_db)):
    if not is_valid_code(code):
        raise ApiError(404, "not_found", "short link not found")  # malformed code → 404 before touching the DB
    row = db.execute("SELECT long_url FROM urls WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "short link not found")
    return RedirectResponse(row["long_url"], status_code=302)
