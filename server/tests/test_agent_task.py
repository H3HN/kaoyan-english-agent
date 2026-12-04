"""Beta B3: 每日学习任务执行器测试（步骤、工具、降级、幂等）。"""
import json
import sqlite3
import unittest
from unittest.mock import patch

import agent_task
from db import SCHEMA, migrate_schema
from plan import update_settings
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


def make_conn(published=True):
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    migrate_schema(conn)
    conn.commit()
    if published:
        result = import_batch(conn, document(), "tester")
        assert result["ok"], result
        passage_id = result["results"][0]["passage_id"]
        transition(conn, passage_id, 1, "publish-practice", "opener")
        conn.execute(
            "INSERT OR IGNORE INTO syllabus_vocabulary"
            " (word, basic_meaning, rare_meaning, exam_frequency, level)"
            " VALUES ('accountability', '责任；问责', '问责制', 9, '核心')"
        )
        conn.commit()
    return conn


class AgentTaskRunnerTests(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        self.addCleanup(self.conn.close)

    def run_task(self, force=True):
        with patch("agent_task.is_configured", return_value=False):
            return agent_task.run_daily_study(self.conn, 1, force=force)

    def test_daily_task_has_five_ordered_steps(self):
        task = self.run_task()
        self.assertEqual(
            [step["step"] for step in task["steps"]],
            ["diagnose", "select", "evidence", "compose", "persist"],
        )
        self.assertEqual(len(task["steps"]), 5)
        self.assertEqual(task["status"], "succeeded")

    def test_each_step_reports_tool_and_duration(self):
        task = self.run_task()
        for step in task["steps"]:
            self.assertTrue(step["tool"])
            self.assertIn(step["status"], {"ok", "failed", "skipped"})
            self.assertGreaterEqual(step["duration_ms"], 0)

    def test_task_is_persisted_and_replayable(self):
        task = self.run_task()
        stored = agent_task.get_task(self.conn, 1, task["task_id"])
        self.assertIsNotNone(stored)
        self.assertEqual(
            [step["step"] for step in stored["steps"]],
            [step["step"] for step in task["steps"]],
        )
        self.assertEqual(stored["result"]["intro"], task["result"]["intro"])

    def test_result_contains_citations_and_sections(self):
        task = self.run_task()
        self.assertGreaterEqual(len(task["result"]["sections"]), 4)
        self.assertGreaterEqual(len(task["result"]["citations"]), 1)
        self.assertIn("选定", task["steps"][1]["summary"])

    def test_result_targets_shape(self):
        task = self.run_task()
        targets = task["result"]["targets"]
        for key in (
            "passage_id",
            "passage_label",
            "sentence_id",
            "sentence_preview",
            "question_id",
            "question_number",
            "question_type",
            "words",
        ):
            self.assertIn(key, targets)
        self.assertTrue(targets["passage_id"])
        self.assertTrue(targets["sentence_id"])
        self.assertTrue(targets["question_id"])
        self.assertIsInstance(targets["question_number"], int)
        self.assertIsInstance(targets["words"], list)
        self.assertTrue(targets["words"])

    def test_force_rotates_question(self):
        first = self.run_task()
        second = self.run_task()
        self.assertNotEqual(
            first["result"]["targets"]["question_id"],
            second["result"]["targets"]["question_id"],
        )

    def test_repeat_same_day_reuses_task(self):
        first = self.run_task()
        second = self.run_task(force=False)
        self.assertTrue(second["reused"])
        self.assertEqual(first["task_id"], second["task_id"])
        self.assertEqual(len(agent_task.list_tasks(self.conn, 1)["items"]), 1)

    def test_force_creates_new_task(self):
        first = self.run_task()
        second = self.run_task()
        self.assertFalse(second["reused"])
        self.assertNotEqual(first["task_id"], second["task_id"])
        self.assertEqual(len(agent_task.list_tasks(self.conn, 1)["items"]), 2)

    def test_empty_bank_degrades_without_exception(self):
        empty = make_conn(published=False)
        self.addCleanup(empty.close)
        with patch("agent_task.is_configured", return_value=False):
            task = agent_task.run_daily_study(empty, 1, force=True)
        self.assertEqual(task["status"], "degraded")
        self.assertEqual(task["steps"][1]["status"], "failed")
        self.assertEqual(task["steps"][2]["status"], "skipped")
        self.assertEqual(task["steps"][3]["status"], "skipped")
        self.assertEqual(task["steps"][4]["status"], "ok")
        self.assertTrue(task["reason"])

    def test_no_model_key_uses_deterministic_compose(self):
        task = self.run_task()
        self.assertFalse(task["llm_used"])
        self.assertEqual(task["steps"][3]["status"], "ok")

    def test_diagnose_failure_degrades_task(self):
        with patch("agent_task.get_report", side_effect=RuntimeError("db down")):
            with patch("agent_task.is_configured", return_value=False):
                task = agent_task.run_daily_study(self.conn, 1, force=True)
        self.assertEqual(task["status"], "degraded")
        self.assertEqual(task["steps"][0]["status"], "failed")
        self.assertTrue(all(step["status"] == "skipped" for step in task["steps"][1:4]))
        self.assertEqual(task["steps"][4]["status"], "ok")
        self.assertIn("db down", task["reason"])

    def test_compose_failure_marks_task_degraded(self):
        with patch("agent_task._compose", side_effect=RuntimeError("compose down")):
            with patch("agent_task.is_configured", return_value=False):
                task = agent_task.run_daily_study(self.conn, 1, force=True)
        self.assertEqual(task["status"], "degraded")
        self.assertEqual(task["steps"][3]["status"], "failed")
        self.assertEqual(task["steps"][4]["status"], "ok")
        self.assertIn("compose down", task["reason"])

    def test_list_tasks_filters_by_status(self):
        self.run_task()
        self.assertEqual(len(agent_task.list_tasks(self.conn, 1, "succeeded")["items"]), 1)
        self.assertEqual(len(agent_task.list_tasks(self.conn, 1, "failed")["items"]), 0)

    def test_get_task_missing_returns_none(self):
        self.assertIsNone(agent_task.get_task(self.conn, 1, "task_missing"))

    def test_task_input_records_force_flag(self):
        task = self.run_task()
        stored = agent_task.get_task(self.conn, 1, task["task_id"])
        self.assertTrue(stored["input"]["force"])

    def test_steps_json_roundtrip_keeps_citations(self):
        task = self.run_task()
        stored = agent_task.get_task(self.conn, 1, task["task_id"])
        citation_steps = [step for step in stored["steps"] if step["citations"]]
        self.assertTrue(citation_steps)
        self.assertTrue(all(isinstance(item, dict) for item in citation_steps[0]["citations"]))


class AgentTaskSelectTests(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        self.addCleanup(self.conn.close)

    def test_select_uses_question_source_sentence(self):
        with patch("agent_task.is_configured", return_value=False):
            report = agent_task._diagnose(self.conn, 1)[0]
            material, _, _ = agent_task._select(self.conn, 1, report)
        self.assertIn("Alpha beta gamma", material["sentence"]["text"])
        self.assertEqual(material["question"]["number"], 21)
        self.assertTrue(material["words"])

    def test_select_prefers_untried_question(self):
        first_id = self.conn.execute(
            "SELECT id FROM exam_questions ORDER BY number LIMIT 1"
        ).fetchone()[0]
        self.conn.execute(
            "INSERT INTO practice_records (user_id, question_id, question_type, user_answer,"
            " correct_answer, is_correct, created_at)"
            " VALUES (1, ?, '细节题', 'B', 'A', 0, datetime('now'))",
            (first_id,),
        )
        self.conn.commit()
        report = agent_task._diagnose(self.conn, 1)[0]
        material, _, _ = agent_task._select(self.conn, 1, report)
        self.assertNotEqual(material["question"]["id"], first_id)

    def test_select_respects_exam_type_preference(self):
        self.conn.execute(
            "INSERT INTO exam_passages (id, year, exam_type, text_number, text,"
            " publication_status) VALUES ('p2', 2024, '英语二', 2, 'Second passage.', 'published')"
        )
        self.conn.execute(
            "INSERT INTO exam_sentences (id, passage_id, year, exam_type, text_number,"
            " paragraph, sentence_index, text, source_label) VALUES"
            " ('s2', 'p2', 2024, '英语二', 2, 1, 1, 'Second passage sentence.', 'label2')"
        )
        self.conn.execute(
            "INSERT INTO exam_questions (id, passage_id, year, exam_type, text_number,"
            " number, question_type, content, options_json, correct_answer,"
            " analysis_json, steps_json, source_sentence_id) VALUES"
            " ('q2', 'p2', 2024, '英语二', 2, 26, '推理题', 'Second question?',"
            " '{}', 'A', '{}', '[]', 's2')"
        )
        update_settings(self.conn, 1, exam_type="英语二")
        self.conn.commit()
        report = agent_task._diagnose(self.conn, 1)[0]
        material, _, _ = agent_task._select(self.conn, 1, report)
        self.assertEqual(material["passage"]["exam_type"], "英语二")
        self.assertEqual(material["sentence"]["id"], "s2")

    def test_select_words_prefers_due_words(self):
        self.conn.execute(
            "INSERT INTO user_vocab_book (user_id, spelling, meaning, next_review) VALUES (1, 'zeta', '希腊字母', '2000-01-01T00:00:00')"
        )
        self.conn.commit()
        report = agent_task._diagnose(self.conn, 1)[0]
        words = agent_task._select_words(self.conn, 1, report)
        self.assertEqual(words[0]["spelling"], "zeta")
        self.assertEqual(words[0]["source"], "单词本到期")


if __name__ == "__main__":
    unittest.main()