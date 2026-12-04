"""用户名 + 密码认证与会话管理（标准库实现，无额外依赖）。"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from typing import Any

USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
MIN_PASSWORD = 6
MAX_PASSWORD = 72
SESSION_DAYS = int(os.getenv("SESSION_DAYS", "30"))
PBKDF2_ROUNDS = 210_000


def _now() -> datetime:
    return datetime.now()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("ascii"), PBKDF2_ROUNDS
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt, digest = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("ascii"), int(rounds)
        ).hex()
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, digest)


def validate_credentials(username: str, password: str) -> str | None:
    if not USERNAME_RE.match(username or ""):
        return "用户名需为 3–32 位字母、数字、下划线或短横线"
    if not MIN_PASSWORD <= len(password or "") <= MAX_PASSWORD:
        return f"密码长度需为 {MIN_PASSWORD}–{MAX_PASSWORD} 位"
    return None


def _public_user(row: sqlite3.Row) -> dict[str, Any]:
    return {"id": row["id"], "username": row["username"], "created_at": row["created_at"]}


def get_user_by_username(conn: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()


def create_user(conn: sqlite3.Connection, username: str, password: str) -> dict[str, Any]:
    error = validate_credentials(username, password)
    if error:
        raise ValueError(error)
    try:
        cursor = conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, hash_password(password)),
        )
        conn.commit()
    except sqlite3.IntegrityError as exc:
        raise ValueError("用户名已被占用") from exc
    row = conn.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _public_user(row)


def authenticate(conn: sqlite3.Connection, username: str, password: str) -> dict[str, Any] | None:
    row = get_user_by_username(conn, username)
    if row is None or not verify_password(password, row["password_hash"]):
        return None
    return _public_user(row)


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expires = (_now() + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO auth_sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (token_hash, user_id, expires),
    )
    conn.commit()
    return token


def get_user_by_session(conn: sqlite3.Connection, token: str) -> dict[str, Any] | None:
    token_hash = hashlib.sha256((token or "").encode("utf-8")).hexdigest()
    row = conn.execute(
        """
        SELECT u.* FROM auth_sessions AS s
        JOIN users AS u ON u.id = s.user_id
        WHERE s.token_hash = ? AND s.expires_at > ?
        """,
        (token_hash, _now().isoformat(timespec="seconds")),
    ).fetchone()
    if row is None:
        return None
    return _public_user(row)


def delete_session(conn: sqlite3.Connection, token: str) -> None:
    token_hash = hashlib.sha256((token or "").encode("utf-8")).hexdigest()
    conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))
    conn.commit()


def purge_expired_sessions(conn: sqlite3.Connection) -> None:
    conn.execute(
        "DELETE FROM auth_sessions WHERE expires_at <= ?",
        (_now().isoformat(timespec="seconds"),),
    )
    conn.commit()


def ensure_legacy_user(conn: sqlite3.Connection) -> int:
    """首次迁移/初始化时建立默认账号，用于承接原有学习数据。"""
    row = conn.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()
    if row is not None:
        return int(row["id"])
    username = os.getenv("DEFAULT_USERNAME", "demo")
    password = os.getenv("DEFAULT_USER_PASSWORD", "demo123456")
    cursor = conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (username, hash_password(password)),
    )
    conn.commit()
    return int(cursor.lastrowid)
