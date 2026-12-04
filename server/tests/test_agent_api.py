"""Beta B3: Agent 任务与对比接口的 HTTP 契约测试。"""
import json
import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as api
from db import SCHEMA, migrate_schema
from question_bank import import_batch, transition


def document():
    passage = (
        "Alpha beta gamma delta epsilon zeta. Reliable feedback helps learners "
        "understand their mistakes and improve faster."
    )
    questions = []
    for number in range(21, 26):
        questions.append(
            {
                "number": number,
                "question_type": "细节题",
                "content": f"What does the author suggest in question {number}?",
                "options": {key: f"Option {key}" for key in "ABCD"},
                "correct_answer": "A",
                "answer_source": "provided",
                "answer_source_note": "Synthetic fixture key",
                "source_quote": "Alpha beta gamma delta epsilon zeta."
                if number == 21
                else "",
                "evidence_note": ""
                if number == 21
                else "Synthetic whole-passage evidence note",
            }
        )
    return {
        "format": "kaoyan-question-bank-v1",
        "passages": [
            {
                "year": 2025,
                "exam_type": "英语一",
                "text_number": 1,
                "source_note": "Synthetic fixture, not a real examination",
                "paragraphs": [passage],
                "questions": questions,
            }
        ],
    }


class AgentApiTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        migrate_schema(self.conn)
        self.conn.commit()
        self.addCleanup(self.conn.close)
        result = import_batch(self.conn, document(), "tester")
        self.assertTrue(result["ok"], result)
        transition(self.conn, result["results"][0]["passage_id"], 1, "publish-practice", "opener")
        self.conn.commit()
        self.sentence_id = self.conn.execute("SELECT id FROM exam_sentences LIMIT 1").fetchone()[0]

        def override():
            yield self.conn

        api.app.dependency_overrides[api.get_db] = override
        api.app.dependency_overrides[api.require_user] = lambda: {"id": 1, "username": "test", "created_at": ""}
        self.addCleanup(api.app.dependency_overrides.clear)
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)

    def create_task(self):
        with patch("agent_task.is_configured", return_value=False):
            return self.client.post(
                "/api/agent/tasks", json={"task_type": "daily_study", "force": True}
            )

    def test_create_task_contract(self):
        response = self.create_task()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        for key in ("task_id", "task_type", "status", "steps", "result", "llm_used", "reused"):
            self.assertIn(key, body)
        self.assertEqual(body["status"], "succeeded")
        self.assertEqual(len(body["steps"]), 5)

    def test_list_tasks_contract(self):
        self.create_task()
        response = self.client.get("/api/agent/tasks")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["items"]), 1)

    def test_list_filter_by_status(self):
        self.create_task()
        ok = self.client.get("/api/agent/tasks", params={"status": "succeeded"})
        failed = self.client.get("/api/agent/tasks", params={"status": "failed"})
        self.assertEqual(len(ok.json()["items"]), 1)
        self.assertEqual(failed.json()["items"], [])

    def test_detail_contract(self):
        task_id = self.create_task().json()["task_id"]
        response = self.client.get(f"/api/agent/tasks/{task_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["task_id"], task_id)

    def test_detail_missing_returns_404(self):
        self.assertEqual(self.client.get("/api/agent/tasks/task_missing").status_code, 404)

    def test_unsupported_task_type_returns_422(self):
        response = self.client.post("/api/agent/tasks", json={"task_type": "unknown"})
        self.assertEqual(response.status_code, 422)

    def test_response_carries_request_id(self):
        response = self.client.get("/api/agent/tasks")
        self.assertTrue(response.headers.get("X-Request-ID"))

    def test_compare_no_key_returns_skipped(self):
        with patch("agent_compare.is_configured", return_value=False):
            response = self.client.post(
                "/api/agent/compare", json={"kind": "sentence", "id": self.sentence_id}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "skipped")

    def test_compare_invalid_kind_returns_422(self):
        response = self.client.post("/api/agent/compare", json={"kind": "passage", "id": "x"})
        self.assertEqual(response.status_code, 422)

    def test_compare_missing_id_returns_404(self):
        with patch("agent_compare.is_configured", return_value=False):
            response = self.client.post(
                "/api/agent/compare", json={"kind": "sentence", "id": "missing"}
            )
        self.assertEqual(response.status_code, 404)

    def test_retired_runs_contract_still_410(self):
        self.assertEqual(self.client.get("/api/agent/runs").status_code, 410)

    # ------------------------------------------------------------------
    # P2: POST /api/agent/tasks/stream (SSE) contract
    # The sync endpoint above must keep working; these tests only assert the
    # additive streaming surface.
    # ------------------------------------------------------------------
    @staticmethod
    def parse_stream(response):
        """Parse `event: X\\ndata: {json}\\n\\n` frames into (event, payload)."""
        events = []
        for block in response.text.split("\n\n"):
            lines = [line for line in block.splitlines() if line.strip()]
            if not lines:
                continue
            event_line = next(line for line in lines if line.startswith("event:"))
            data_line = next(line for line in lines if line.startswith("data:"))
            events.append(
                (
                    event_line[len("event:"):].strip(),
                    json.loads(data_line[len("data:"):].strip()),
                )
            )
        return events

    def post_stream(self, force=True, extra_patches=None):
        patches = [patch("agent_task.is_configured", return_value=False)]
        patches.extend(extra_patches or [])
        for patcher in patches:
            patcher.start()
        try:
            response = self.client.post(
                "/api/agent/tasks/stream",
                json={"task_type": "daily_study", "force": force},
            )
            events = self.parse_stream(response)
        finally:
            for patcher in reversed(patches):
                patcher.stop()
        return response, events

    def test_stream_returns_event_stream_media_type(self):
        response, _ = self.post_stream()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.headers["content-type"].startswith("text/event-stream"),
            response.headers.get("content-type"),
        )
        self.assertEqual(response.headers.get("cache-control"), "no-cache")

    def test_stream_emits_one_step_per_completed_step_then_done(self):
        _, events = self.post_stream()
        self.assertEqual([kind for kind, _ in events], ["step"] * 5 + ["done"])
        self.assertEqual(
            [payload["step"] for kind, payload in events if kind == "step"],
            ["diagnose", "select", "evidence", "compose", "persist"],
        )
        for kind, payload in events:
            if kind == "step":
                self.assertIn(payload["status"], {"ok", "failed", "skipped"})
                self.assertTrue(payload["tool"])
                self.assertGreaterEqual(payload["duration_ms"], 0)

    def test_stream_done_payload_is_complete_task(self):
        _, events = self.post_stream()
        kind, task = events[-1]
        self.assertEqual(kind, "done")
        for key in (
            "task_id",
            "task_type",
            "status",
            "input",
            "steps",
            "result",
            "llm_used",
            "reason",
            "created_at",
            "finished_at",
            "reused",
        ):
            self.assertIn(key, task)
        self.assertEqual(task["task_type"], "daily_study")
        self.assertEqual(task["status"], "succeeded")
        self.assertFalse(task["reused"])
        self.assertEqual(
            [step["step"] for step in task["steps"]],
            ["diagnose", "select", "evidence", "compose", "persist"],
        )
        # The done payload must carry the same steps streamed before it.
        streamed = [payload for kind, payload in events if kind == "step"]
        self.assertEqual(
            [step["step"] for step in streamed],
            [step["step"] for step in task["steps"]],
        )
        self.assertTrue(task["result"]["targets"]["question_id"])
        self.assertTrue(task["result"]["citations"])

    def test_stream_reuses_existing_task_without_step_events(self):
        created = self.create_task().json()
        self.assertFalse(created["reused"])
        _, events = self.post_stream(force=False)
        self.assertEqual([kind for kind, _ in events], ["done"])
        self.assertTrue(events[0][1]["reused"])
        self.assertEqual(events[0][1]["task_id"], created["task_id"])

    def test_stream_force_creates_distinct_tasks(self):
        _, first_events = self.post_stream(force=True)
        _, second_events = self.post_stream(force=True)
        first_task = first_events[-1][1]
        second_task = second_events[-1][1]
        self.assertFalse(first_task["reused"])
        self.assertFalse(second_task["reused"])
        self.assertNotEqual(first_task["task_id"], second_task["task_id"])
        self.assertNotEqual(
            first_task["result"]["targets"]["question_id"],
            second_task["result"]["targets"]["question_id"],
        )

    def test_stream_degrades_when_diagnose_fails(self):
        response, events = self.post_stream(
            extra_patches=[patch("agent_task.get_report", side_effect=RuntimeError("db down"))]
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([kind for kind, _ in events], ["step"] * 5 + ["done"])
        self.assertEqual(
            [(payload["step"], payload["status"]) for kind, payload in events if kind == "step"],
            [
                ("diagnose", "failed"),
                ("select", "skipped"),
                ("evidence", "skipped"),
                ("compose", "skipped"),
                ("persist", "ok"),
            ],
        )
        task = events[-1][1]
        self.assertEqual(task["status"], "degraded")
        self.assertIn("db down", task["reason"])
        self.assertEqual(task["result"]["sections"], [])

    def test_stream_unsupported_task_type_returns_422(self):
        response = self.client.post(
            "/api/agent/tasks/stream",
            json={"task_type": "unknown", "force": True},
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()