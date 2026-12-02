"""Link create, redirect and own-link management routes (spec R3-R7)."""
import sqlite3
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.ratelimit import limit_by_ip, limit_by_user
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
    user_id: int = Depends(limit_by_user),
    db: sqlite3.Connection = Depends(get_db),
):
    base_url = request.app.state.settings.base_url
    long_url = validate_long_url(body.long_url, base_url)
    return to_out(insert_link(db, user_id, long_url), base_url)


def get_owned_link(db: sqlite3.Connection, code: str, user_id: int) -> sqlite3.Row:
    # spec §2: 403 for someone else's link, 404 if missing (or malformed code)
    if not is_valid_code(code):
        raise ApiError(404, "not_found", "short link not found")
    row = db.execute("SELECT * FROM urls WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "short link not found")
    if row["user_id"] != user_id:
        raise ApiError(403, "forbidden", "this link belongs to another user")
    return row


# Declared before /urls/{code} so the static path is matched first
@router.get("/urls")  # R5: own links only, newest first
def list_links(
    request: Request,
    limit: int = Query(20, ge=1, le=100),  # bad values -> 422 invalid_param (T31, RF5)
    offset: int = Query(0, ge=0),
    user_id: int = Depends(limit_by_user),
    db: sqlite3.Connection = Depends(get_db),
):
    base_url = request.app.state.settings.base_url
    rows = db.execute(
        "SELECT * FROM urls WHERE user_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
        (user_id, limit, offset),
    ).fetchall()
    total = db.execute("SELECT COUNT(*) FROM urls WHERE user_id = ?", (user_id,)).fetchone()[0]
    return {"items": [to_out(r, base_url) for r in rows], "limit": limit, "offset": offset, "total": total}


@router.get("/urls/{code}")  # R6
def get_link(
    code: str,
    request: Request,
    user_id: int = Depends(limit_by_user),
    db: sqlite3.Connection = Depends(get_db),
):
    return to_out(get_owned_link(db, code, user_id), request.app.state.settings.base_url)


@router.put("/urls/{code}")  # R6: code never changes, only long_url
def update_link(
    code: str,
    body: CreateLink,
    request: Request,
    user_id: int = Depends(limit_by_user),
    db: sqlite3.Connection = Depends(get_db),
):
    base_url = request.app.state.settings.base_url
    long_url = validate_long_url(body.long_url, base_url)  # before ownership: bad body is 422 for anyone (T36)
    get_owned_link(db, code, user_id)  # 403 leaves the row untouched (T37)
    db.execute("UPDATE urls SET long_url = ? WHERE code = ?", (long_url, code))
    db.commit()
    return to_out(db.execute("SELECT * FROM urls WHERE code = ?", (code,)).fetchone(), base_url)


@router.delete("/urls/{code}", status_code=204)  # R7: hard delete; redirect then 404 (T26)
def delete_link(
    code: str,
    user_id: int = Depends(limit_by_user),
    db: sqlite3.Connection = Depends(get_db),
):
    get_owned_link(db, code, user_id)  # second delete -> 404 (T41)
    db.execute("DELETE FROM urls WHERE code = ?", (code,))
    db.commit()
    return Response(status_code=204)


@redirect_router.get("/{code}")  # R4: 302, no login needed; R8: per-IP limit
def redirect(code: str, db: sqlite3.Connection = Depends(get_db), _: None = Depends(limit_by_ip("redirect", "rate_redirect_per_min"))):
    if not is_valid_code(code):
        raise ApiError(404, "not_found", "short link not found")  # malformed code → 404 before touching the DB
    row = db.execute("SELECT long_url FROM urls WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "short link not found")
    return RedirectResponse(row["long_url"], status_code=302)
