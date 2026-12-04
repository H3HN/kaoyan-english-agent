"""Beta B3: Agent 任务与对比接口的 HTTP 契约测试。"""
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


if __name__ == "__main__":
    unittest.main()