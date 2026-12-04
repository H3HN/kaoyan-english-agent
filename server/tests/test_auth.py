"""Username/password login and per-user data isolation."""
import sqlite3
import unittest

from fastapi.testclient import TestClient

import app as api
from db import SCHEMA, migrate_schema


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        migrate_schema(self.conn)
        self.conn.commit()
        self.addCleanup(self.conn.close)

        def override():
            yield self.conn

        api.app.dependency_overrides[api.get_db] = override
        self.addCleanup(api.app.dependency_overrides.clear)

    def client(self) -> TestClient:
        client = TestClient(api.app)
        self.addCleanup(client.close)
        return client

    def test_state_requires_login(self):
        self.assertEqual(self.client().get("/api/state").status_code, 401)

    def test_register_login_and_wordbook_isolation(self):
        alice = self.client()
        response = alice.post(
            "/api/auth/register",
            json={"username": "alice", "password": "alice-pass"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["username"], "alice")
        self.assertTrue(alice.post("/api/wordbook", json={"spelling": "alpha", "meaning": "甲"}).json()["ok"])
        self.assertEqual(
            [item["spelling"] for item in alice.get("/api/state").json()["words"]],
            ["alpha"],
        )

        bob = self.client()
        self.assertEqual(
            bob.post("/api/auth/register", json={"username": "bob", "password": "bob-pass"}).status_code,
            200,
        )
        self.assertEqual(bob.get("/api/state").json()["words"], [])
        self.assertTrue(bob.post("/api/wordbook", json={"spelling": "beta", "meaning": "乙"}).json()["ok"])
        self.assertEqual(
            [item["spelling"] for item in bob.get("/api/state").json()["words"]],
            ["beta"],
        )
        self.assertEqual(
            [item["spelling"] for item in alice.get("/api/state").json()["words"]],
            ["alpha"],
        )
        self.assertFalse(
            self.conn.execute(
                "SELECT 1 FROM user_vocab_book WHERE spelling = 'beta' AND user_id = "
                "(SELECT id FROM users WHERE username = 'alice')"
            ).fetchone()
        )

    def test_logout_invalidates_session(self):
        client = self.client()
        client.post("/api/auth/register", json={"username": "carol", "password": "carol-pass"})
        self.assertEqual(client.get("/api/auth/me").status_code, 200)
        self.assertEqual(client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(client.get("/api/auth/me").status_code, 401)

    def test_duplicate_username_is_rejected(self):
        client = self.client()
        payload = {"username": "dave", "password": "dave-pass"}
        self.assertEqual(client.post("/api/auth/register", json=payload).status_code, 200)
        duplicate = self.client().post("/api/auth/register", json=payload)
        self.assertEqual(duplicate.status_code, 422)


if __name__ == "__main__":
    unittest.main()
