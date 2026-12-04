"""Admin monitor tests: agent runs, practice analytics, breakdown and wordbook."""
import os
import sqlite3
import unittest
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

import app as api
from db import SCHEMA, migrate_schema

TOKEN = "test-admin-token"
HEADERS = {"X-Admin-Token": TOKEN}


def make_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    migrate_schema(conn)
    conn.commit()
    return conn


def seed_monitor(conn: sqlite3.Connection) -> None:
    today = date.today()
    yesterday = today - timedelta(days=1)
    conn.executemany(
        "INSERT INTO agent_runs (workflow, input_json, output_json, tool_trace_json,"
        " created_at) VALUES (?, '{}', '{}', '[]', ?)",
        [
            ("chat", f"{today.isoformat()}T09:00:00"),
            ("sentence", f"{today.isoformat()}T10:00:00"),
            ("sentence", f"{yesterday.isoformat()}T10:00:00"),
        ],
    )
    conn.executemany(
        "INSERT INTO practice_records (user_id, question_id, question_type, user_answer,"
        " correct_answer, is_correct, trap_type, created_at)"
        " VALUES (1, ?, ?, 'B', 'A', ?, ?, ?)",
        [
            ("q1", "细节题", 1, None, f"{today.isoformat()}T08:00:00"),
            ("q2", "细节题", 0, "偷换概念", f"{today.isoformat()}T08:30:00"),
            ("q3", "推理题", 1, None, f"{yesterday.isoformat()}T08:00:00"),
        ],
    )
    conn.execute(
        "INSERT INTO exam_passages (id, year, exam_type, text_number, text,"
        " publication_status) VALUES ('p1', 2018, '英语一', 1, 'text', 'published')"
    )
    conn.execute(
        "INSERT INTO exam_sentences (id, passage_id, year, exam_type, text_number,"
        " paragraph, sentence_index, text, source_label)"
        " VALUES ('s1', 'p1', 2018, '英语一', 1, 1, 1, 'A sentence.', 'label')"
    )
    conn.execute(
        "INSERT INTO sentence_breakdowns (sentence_id, data_json, llm_used)"
        " VALUES ('s1', '{}', 0)"
    )
    conn.execute(
        "INSERT INTO user_vocab_book (user_id, spelling, meaning, next_review)"
        " VALUES (1, 'abandon', '放弃', ?)",
        (f"{yesterday.isoformat()}T00:00:00",),
    )
    conn.executemany(
        "INSERT INTO agent_tasks (id, user_id, task_type, status, input_json, steps_json,"
        " result_json, llm_used, reason, created_at, finished_at)"
        " VALUES (?, 1, ?, ?, '{}', ?, '{}', ?, ?, ?, ?)",
        [
            (
                "t1", "daily_study", "succeeded",
                '[{"step":"diagnose","duration_ms":2},{"step":"persist","duration_ms":3}]',
                0, "", f"{today.isoformat()}T09:00:00", f"{today.isoformat()}T09:00:01",
            ),
            (
                "t2", "daily_study", "degraded",
                '[{"step":"diagnose","duration_ms":1}]',
                0, "取证失败", f"{today.isoformat()}T10:00:00", f"{today.isoformat()}T10:00:01",
            ),
            (
                "t3", "daily_study", "failed",
                "[]",
                1, "落库失败", f"{yesterday.isoformat()}T10:00:00", f"{yesterday.isoformat()}T10:00:01",
            ),
        ],
    )
    conn.commit()


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.previous_token = os.environ.get("ADMIN_TOKEN")
        os.environ["ADMIN_TOKEN"] = TOKEN
        self.addCleanup(self._restore_token)
        self.conn = make_conn()
        self.addCleanup(self.conn.close)
        seed_monitor(self.conn)

        def override():
            yield self.conn

        api.app.dependency_overrides[api.get_db] = override
        api.app.dependency_overrides[api.require_user] = lambda: {"id": 1, "username": "test", "created_at": ""}
        self.addCleanup(api.app.dependency_overrides.clear)
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)

    def _restore_token(self):
        if self.previous_token is None:
            os.environ.pop("ADMIN_TOKEN", None)
        else:
            os.environ["ADMIN_TOKEN"] = self.previous_token

    def test_requires_admin_token(self):
        self.assertEqual(self.client.get("/api/admin/monitor").status_code, 401)

    def test_monitor_aggregates_runs(self):
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        self.assertEqual(payload["days"], 7)
        self.assertEqual(payload["runs"]["total"], 3)
        self.assertEqual(
            payload["runs"]["by_workflow"][0], {"workflow": "sentence", "count": 2}
        )
        self.assertEqual(len(payload["runs"]["daily"]), 7)
        self.assertEqual(payload["runs"]["daily"][-1]["count"], 2)
        self.assertEqual(payload["runs"]["daily"][-2]["count"], 1)

    def test_monitor_aggregates_practice(self):
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        practice = payload["practice"]
        self.assertEqual(practice["total"], 3)
        self.assertEqual(practice["correct"], 2)
        self.assertEqual(practice["accuracy"], 0.67)
        detail = next(
            item for item in practice["by_type"] if item["type"] == "细节题"
        )
        self.assertEqual(detail["total"], 2)
        self.assertEqual(detail["correct"], 1)
        self.assertEqual(detail["accuracy"], 0.5)
        self.assertEqual(len(practice["daily"]), 7)
        self.assertEqual(practice["daily"][-1]["count"], 2)

    def test_monitor_breakdowns_and_wordbook(self):
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        self.assertEqual(payload["breakdowns"]["total"], 1)
        self.assertEqual(payload["breakdowns"]["llm_used"], 0)
        self.assertEqual(payload["breakdowns"]["llm_ratio"], 0)
        self.assertEqual(payload["wordbook"]["total"], 1)
        self.assertEqual(payload["wordbook"]["due"], 1)

    def test_monitor_aggregates_agent_tasks(self):
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        tasks = payload["tasks"]
        self.assertEqual(tasks["total"], 3)
        self.assertEqual(tasks["succeeded"], 1)
        self.assertEqual(tasks["success_rate"], 0.33)
        self.assertEqual(tasks["llm_used"], 1)
        self.assertEqual(tasks["llm_ratio"], 0.33)
        self.assertEqual(tasks["avg_duration_ms"], 2)
        self.assertEqual(len(tasks["daily"]), 7)
        self.assertEqual(tasks["daily"][-1]["count"], 2)
        self.assertEqual(tasks["daily"][-2]["count"], 1)
        self.assertEqual(len(tasks["recent"]), 3)
        self.assertEqual(tasks["recent"][0]["task_id"], "t2")
        self.assertEqual(tasks["recent"][0]["reason"], "取证失败")
        self.assertEqual(tasks["recent"][0]["step_count"], 1)

    def test_monitor_keeps_legacy_aggregates(self):
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        for key in ("runs", "practice", "breakdowns", "wordbook"):
            self.assertIn(key, payload)
        self.assertEqual(payload["runs"]["total"], 3)
        self.assertEqual(payload["practice"]["total"], 3)

    def test_monitor_empty_database_returns_zeroes(self):
        empty = make_conn()
        self.addCleanup(empty.close)

        def override():
            yield empty

        api.app.dependency_overrides[api.get_db] = override
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        self.assertEqual(payload["runs"]["total"], 0)
        self.assertEqual(payload["practice"]["accuracy"], 0)
        self.assertEqual(payload["breakdowns"]["llm_ratio"], 0)
        self.assertEqual(len(payload["practice"]["daily"]), 7)
        self.assertEqual(payload["tasks"]["total"], 0)
        self.assertEqual(payload["tasks"]["success_rate"], 0)
        self.assertEqual(payload["tasks"]["avg_duration_ms"], 0)
        self.assertEqual(payload["tasks"]["recent"], [])

    # ------------------------------------------------------------------
    # P2: agent_tasks aggregation edge cases added on top of the legacy
    # `runs` / `practice` / `breakdowns` / `wordbook` payload.
    # ------------------------------------------------------------------
    def test_monitor_tasks_by_status_breakdown(self):
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        tasks = payload["tasks"]
        by_status = {item["status"]: item["count"] for item in tasks["by_status"]}
        self.assertEqual(
            by_status, {"succeeded": 1, "degraded": 1, "failed": 1}
        )
        # by_status must be a list of {status, count} dicts, not a raw mapping.
        self.assertTrue(all(set(item) == {"status", "count"} for item in tasks["by_status"]))
        # Adding tasks must not reshape the legacy aggregates.
        for key in ("runs", "practice", "breakdowns", "wordbook"):
            self.assertIn(key, payload)
        self.assertEqual(payload["runs"]["total"], 3)
        self.assertEqual(payload["wordbook"]["due"], 1)

    def test_monitor_tasks_daily_is_contiguous_seven_days(self):
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        daily = payload["tasks"]["daily"]
        self.assertEqual(len(daily), 7)
        expected_days = [
            (date.today() - timedelta(days=offset)).isoformat()
            for offset in range(6, -1, -1)
        ]
        self.assertEqual([item["date"] for item in daily], expected_days)
        self.assertEqual(daily[-1]["count"], 2)
        self.assertEqual(daily[-2]["count"], 1)
        self.assertTrue(all(item["count"] == 0 for item in daily[:-2]))

    def test_monitor_recent_limits_to_ten_and_orders_desc(self):
        rows = [
            (
                f"u{index:02d}",
                "daily_study",
                "succeeded",
                "[]",
                0,
                "",
                f"{date.today().isoformat()}T11:{index:02d}:00",
                f"{date.today().isoformat()}T11:{index:02d}:01",
            )
            for index in range(1, 13)
        ]
        self.conn.executemany(
            "INSERT INTO agent_tasks (id, user_id, task_type, status, input_json, steps_json,"
            " result_json, llm_used, reason, created_at, finished_at)"
            " VALUES (?, 1, ?, ?, '{}', ?, '{}', ?, ?, ?, ?)",
            rows,
        )
        self.conn.commit()
        payload = self.client.get("/api/admin/monitor", headers=HEADERS).json()
        recent = payload["tasks"]["recent"]
        self.assertEqual(payload["tasks"]["total"], 15)
        self.assertEqual(len(recent), 10)
        self.assertEqual(recent[0]["task_id"], "u12")
        self.assertEqual(recent[-1]["task_id"], "u03")
        self.assertNotIn("u02", [item["task_id"] for item in recent])
        created = [item["created_at"] for item in recent]
        self.assertEqual(created, sorted(created, reverse=True))

    def test_monitor_recent_tolerates_corrupt_steps_json(self):
        self.conn.execute(
            "INSERT INTO agent_tasks (id, user_id, task_type, status, input_json, steps_json,"
            " result_json, llm_used, reason, created_at, finished_at)"
            " VALUES ('bad', 1, 'daily_study', 'succeeded', '{}', 'not-json', '{}',"
            " 0, '', ?, ?)",
            (
                f"{date.today().isoformat()}T12:00:00",
                f"{date.today().isoformat()}T12:00:01",
            ),
        )
        self.conn.commit()
        response = self.client.get("/api/admin/monitor", headers=HEADERS)
        self.assertEqual(response.status_code, 200)
        tasks = response.json()["tasks"]
        self.assertEqual(tasks["total"], 4)
        self.assertEqual(tasks["recent"][0]["task_id"], "bad")
        self.assertEqual(tasks["recent"][0]["step_count"], 0)
        # Corrupt rows are skipped instead of poisoning the duration average.
        self.assertEqual(tasks["avg_duration_ms"], 2)


if __name__ == "__main__":
    unittest.main()