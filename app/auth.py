"""Auth router (register, login) and the get_current_user dependency (spec R1, R2)."""
import sqlite3
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.db import get_db
from app.errors import ApiError
from app.security import unauthorized, create_token, decode_token, hash_password, verify_password
from app.validation import check_password, normalize_email

router = APIRouter(prefix="/auth")


class Credentials(BaseModel):
    # Any so validation.py, not Pydantic, decides error codes (spec §4)
    email: Any = None
    password: Any = None


@router.post("/register", status_code=201)  # R1
def register(body: Credentials, db: sqlite3.Connection = Depends(get_db)):
    email = normalize_email(body.email)
    password = check_password(body.password)
    try:
        cur = db.execute(
            "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
            (email, hash_password(password), datetime.now(timezone.utc).isoformat()),
        )
        db.commit()  # sqlite3 does not autocommit inserts
    except sqlite3.IntegrityError:
        # T06: rely on UNIQUE constraint, no check-then-insert race
        raise ApiError(409, "email_taken", "email is already registered") from None
    return {"user_id": cur.lastrowid, "email": email}


def _invalid_credentials() -> ApiError:
    # same 401 for unknown email, wrong password and malformed input (spec §4)
    return ApiError(401, "invalid_credentials", "invalid email or password")


@router.post("/login")  # R2
def login(body: Credentials, request: Request, db: sqlite3.Connection = Depends(get_db)):
    try:
        email = normalize_email(body.email)
    except ApiError:
        raise _invalid_credentials() from None  # login never returns 422
    # password policy is applied at register only; login just compares the hash
    password = body.password
    if not isinstance(password, str) or not password:
        raise _invalid_credentials()
    row = db.execute("SELECT id, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if row is None or not verify_password(password, row["password_hash"]):
        raise _invalid_credentials()
    settings = request.app.state.settings
    token = create_token(row["id"], settings)  # real time: PyJWT validates exp against wall clock
    return {"access_token": token, "token_type": "bearer", "expires_in": settings.jwt_ttl_seconds}


def get_current_user(request: Request, db: sqlite3.Connection = Depends(get_db)) -> int:
    """Return the authenticated user id; any failure is the same 401 (spec §4)."""
    parts = request.headers.get("Authorization", "").split(" ")
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise unauthorized()
    user_id = decode_token(parts[1], request.app.state.settings)
    if db.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone() is None:
        raise unauthorized()  # token for a deleted/nonexistent user
    return user_id
