"""Shared helpers for the multiuser-aware backend tests."""
from __future__ import annotations

import sqlite3
import unittest

TEST_USER_ID = 1
TEST_USER = {"id": TEST_USER_ID, "username": "test", "created_at": ""}


def ensure_test_user(conn: sqlite3.Connection) -> int:
    conn.execute(
        "INSERT OR IGNORE INTO users (id, username, password_hash) VALUES (?, ?, ?)",
        (TEST_USER_ID, "test", "test-only"),
    )
    conn.commit()
    return TEST_USER_ID


class AuthOverrideMixin(unittest.TestCase):
    """Bypass the session cookie for API tests that use their own database."""

    def override_auth(self) -> None:
        import app as api

        api.app.dependency_overrides[api.require_user] = lambda: TEST_USER
        self.addCleanup(api.app.dependency_overrides.pop, api.require_user, None)
