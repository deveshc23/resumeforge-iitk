"""Secure SQLite authentication & cloud-saved resume store (zero external deps).

Security properties:
  - Strictly enforces official @iitk.ac.in email addresses (lowercase normalized).
  - Passwords hashed with memory-hard hashlib.scrypt (16-byte random salt per user).
  - Constant-time hash comparison via hmac.compare_digest.
  - Session tokens and password-reset tokens are 256-bit cryptographically random secrets;
    ONLY their SHA-256 hashes are stored in SQLite.
  - Password reset tokens expire in 30 minutes, are single-use, and invalidate all existing
    sessions on reset.
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Dict, Optional, Tuple


DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "resumeforge.db"
DB_PATH = Path(os.environ.get("AUTH_DB_PATH", str(DEFAULT_DB)))

SESSION_TTL_SEC = 60 * 60 * 24 * 14  # 14 days
RESET_TTL_SEC = 60 * 30  # 30 minutes
IITK_EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@iitk\.ac\.in$")

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1


@contextlib.contextmanager
def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS password_resets (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS user_resumes (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                document_json TEXT NOT NULL,
                updated_at INTEGER NOT NULL
            );
            """
        )


def normalize_iitk_email(email: str) -> str:
    return (email or "").strip().lower()


def validate_iitk_email(email: str) -> Tuple[bool, str]:
    norm = normalize_iitk_email(email)
    if not norm:
        return False, "Please enter your IIT Kanpur email ID."
    if not IITK_EMAIL_RE.match(norm):
        return False, "Only official @iitk.ac.in email addresses are allowed."
    return True, norm


def validate_password(password: str) -> Tuple[bool, str]:
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password is too long (max 128 characters)."
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_letter and has_digit):
        return False, "Password must include at least one letter and one number."
    return True, ""


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P)
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algo, n_s, r_s, p_s, salt_hex, dk_hex = stored.split("$")
        if algo != "scrypt":
            return False
        dk = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
        )
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_user(email: str, password: str, name: str = "", initial_doc: Optional[Dict] = None) -> Dict:
    ok_em, norm_or_err = validate_iitk_email(email)
    if not ok_em:
        return {"ok": False, "error": norm_or_err, "status": 400}
    ok_pw, pw_err = validate_password(password)
    if not ok_pw:
        return {"ok": False, "error": pw_err, "status": 400}

    now = int(time.time())
    pw_hash = _hash_password(password)
    clean_name = (name or "").strip()[:80]
    try:
        with _connect() as conn:
            cur = conn.execute(
                "INSERT INTO users (email, name, password_hash, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (norm_or_err, clean_name, pw_hash, now, now),
            )
            user_id = cur.lastrowid
            if initial_doc is not None:
                conn.execute(
                    "INSERT INTO user_resumes (user_id, document_json, updated_at) VALUES (?, ?, ?)",
                    (user_id, json.dumps(initial_doc), now),
                )
    except sqlite3.IntegrityError:
        return {"ok": False, "error": "An account with this @iitk.ac.in email already exists. Please sign in.", "status": 409}

    token = create_session(user_id)
    return {
        "ok": True,
        "token": token,
        "user": {"id": user_id, "email": norm_or_err, "name": clean_name},
    }


def authenticate_user(email: str, password: str) -> Dict:
    ok_em, norm_or_err = validate_iitk_email(email)
    if not ok_em:
        return {"ok": False, "error": "Invalid email or password.", "status": 401}
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, email, name, password_hash FROM users WHERE email = ?",
            (norm_or_err,),
        ).fetchone()
    if not row or not _verify_password(password or "", row["password_hash"]):
        return {"ok": False, "error": "Invalid email or password.", "status": 401}
    token = create_session(int(row["id"]))
    return {
        "ok": True,
        "token": token,
        "user": {"id": int(row["id"]), "email": row["email"], "name": row["name"]},
    }


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with _connect() as conn:
        # Clean up expired sessions opportunistically
        conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (_hash_token(token), user_id, now, now + SESSION_TTL_SEC),
        )
    return token


def get_user_by_session(token: Optional[str]) -> Optional[Dict]:
    if not token:
        return None
    now = int(time.time())
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.name
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ? AND s.expires_at >= ?
            """,
            (_hash_token(token), now),
        ).fetchone()
    if not row:
        return None
    return {"id": int(row["id"]), "email": row["email"], "name": row["name"]}


def delete_session(token: Optional[str]) -> None:
    if not token:
        return
    with _connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))


def create_password_reset(email: str) -> Optional[Tuple[str, Dict]]:
    """Create a single-use 30-min reset token if user exists; returns (raw_token, user)."""
    ok_em, norm = validate_iitk_email(email)
    if not ok_em:
        return None
    now = int(time.time())
    with _connect() as conn:
        row = conn.execute("SELECT id, email, name FROM users WHERE email = ?", (norm,)).fetchone()
        if not row:
            return None
        user_id = int(row["id"])
        # Invalidate any older unused reset tokens for this user
        conn.execute("DELETE FROM password_resets WHERE user_id = ? OR expires_at < ?", (user_id, now))
        raw_token = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO password_resets (token_hash, user_id, created_at, expires_at, used) VALUES (?, ?, ?, ?, 0)",
            (_hash_token(raw_token), user_id, now, now + RESET_TTL_SEC),
        )
    return raw_token, {"id": user_id, "email": row["email"], "name": row["name"]}


def consume_password_reset(raw_token: str, new_password: str) -> Dict:
    if not raw_token or len(raw_token) < 20:
        return {"ok": False, "error": "Invalid or expired reset link.", "status": 400}
    ok_pw, pw_err = validate_password(new_password)
    if not ok_pw:
        return {"ok": False, "error": pw_err, "status": 400}

    now = int(time.time())
    th = _hash_token(raw_token.strip())
    with _connect() as conn:
        row = conn.execute(
            "SELECT user_id, expires_at, used FROM password_resets WHERE token_hash = ?",
            (th,),
        ).fetchone()
        if not row or int(row["used"]) == 1 or int(row["expires_at"]) < now:
            return {"ok": False, "error": "This reset link is invalid or has expired. Please request a new one.", "status": 400}

        user_id = int(row["user_id"])
        new_hash = _hash_password(new_password)
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
            (new_hash, now, user_id),
        )
        conn.execute("UPDATE password_resets SET used = 1 WHERE token_hash = ?", (th,))
        # Security best practice: revoke all existing sessions after password change
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        u = conn.execute("SELECT id, email, name FROM users WHERE id = ?", (user_id,)).fetchone()

    session_token = create_session(user_id)
    return {
        "ok": True,
        "token": session_token,
        "user": {"id": int(u["id"]), "email": u["email"], "name": u["name"]},
    }


def save_user_resume(user_id: int, doc: Dict) -> int:
    now = int(time.time())
    payload = json.dumps(doc)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO user_resumes (user_id, document_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                document_json = excluded.document_json,
                updated_at = excluded.updated_at
            """,
            (user_id, payload, now),
        )
    return now


def load_user_resume(user_id: int) -> Optional[Dict]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT document_json, updated_at FROM user_resumes WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        return None
    return {"document": json.loads(row["document_json"]), "updated_at": int(row["updated_at"])}


# Ensure schema exists on import
init_db()
