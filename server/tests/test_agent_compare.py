"""Beta B3: 领域定制对比实验的指标与降级测试。"""
import json
import sqlite3
import unittest
from unittest.mock import patch

import agent_compare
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


def make_conn():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    migrate_schema(conn)
    conn.commit()
    result = import_batch(conn, document(), "tester")
    assert result["ok"], result
    transition(conn, result["results"][0]["passage_id"], 1, "publish-practice", "opener")
    return conn


class MetricTests(unittest.TestCase):
    def test_metrics_on_known_input(self):
        raw = json.dumps(
            {
                "main": "主干",
                "clauses": ["定语从句"],
                "modifiers": [],
                "translation": "",
                "grammar": [],
                "note": "[出处：2025 英语一 Text 1 第1段第1句] 第2段第1句",
            },
            ensure_ascii=False,
        )
        metrics = agent_compare._evaluate(raw, agent_compare.SENTENCE_FIELDS)["metrics"]
        self.assertEqual(metrics["term_hits"], 3)
        self.assertEqual(metrics["structure_score"], 40)
        self.assertEqual(metrics["citation_count"], 2)
        self.assertTrue(metrics["json_valid"])

    def test_json_invalid_scores_zero(self):
        metrics = agent_compare._evaluate("not a json object", agent_compare.SENTENCE_FIELDS)["metrics"]
        self.assertEqual(metrics["structure_score"], 0)
        self.assertFalse(metrics["json_valid"])

    def test_partial_structure_score(self):
        raw = json.dumps({"main": "主干", "clauses": [], "modifiers": [], "translation": "译文", "grammar": []})
        metrics = agent_compare._evaluate(raw, agent_compare.SENTENCE_FIELDS)["metrics"]
        self.assertEqual(metrics["structure_score"], 40)

    def test_markdown_fence_is_parsed(self):
        raw = '```json\n{"main": "主干", "clauses": [], "modifiers": [], "translation": "", "grammar": []}\n```'
        metrics = agent_compare._evaluate(raw, agent_compare.SENTENCE_FIELDS)["metrics"]
        self.assertTrue(metrics["json_valid"])
        self.assertEqual(metrics["structure_score"], 20)

    def test_count_terms_pure_function(self):
        text = "主干与从句，同义替换、干扰项、陷阱"
        self.assertEqual(agent_compare._count_terms(text), 5)
        self.assertEqual(agent_compare._count_terms(""), 0)

    def test_structure_score_pure_function(self):
        parsed = {
            "main": "x",
            "clauses": ["y"],
            "modifiers": [],
            "translation": "",
            "grammar": [],
        }
        self.assertEqual(
            agent_compare._structure_score(parsed, agent_compare.SENTENCE_FIELDS), 40
        )
        self.assertEqual(
            agent_compare._structure_score(None, agent_compare.SENTENCE_FIELDS), 0
        )

    def test_citation_count_pure_function(self):
        text = "[出处：2025 英语一 Text 1 第1段第1句] 另见 第2段第3句，以及 第X段第Y句"
        self.assertEqual(agent_compare._citation_count(text), 2)
        self.assertEqual(agent_compare._citation_count(""), 0)

    def test_parse_json_pure_function(self):
        self.assertEqual(agent_compare._parse_json('{"a": 1}'), {"a": 1})
        self.assertEqual(agent_compare._parse_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertIsNone(agent_compare._parse_json("not json"))
        self.assertIsNone(agent_compare._parse_json("[1, 2]"))


class CompareFlowTests(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        self.addCleanup(self.conn.close)
        self.sentence_id = self.conn.execute("SELECT id FROM exam_sentences LIMIT 1").fetchone()[0]
        self.question_id = self.conn.execute("SELECT id FROM exam_questions LIMIT 1").fetchone()[0]

    def test_no_key_returns_skipped_without_metrics(self):
        with patch("agent_compare.is_configured", return_value=False):
            result = agent_compare.compare(self.conn, "sentence", self.sentence_id)
        self.assertEqual(result["status"], "skipped")
        self.assertIsNone(result["generic"])
        self.assertIsNone(result["domain"])
        self.assertIsNone(result["delta"])

    def test_generator_failure_returns_failed(self):
        with patch("agent_compare.is_configured", return_value=True):
            result = agent_compare.compare(
                self.conn, "sentence", self.sentence_id, generator=lambda system, user: None
            )
        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["delta"])

    def test_delta_is_domain_minus_generic(self):
        def generator(system, user):
            if system == agent_compare.COMPARE_PROMPTS["domain"]["sentence"]:
                return json.dumps(
                    {
                        "main": "主干",
                        "clauses": ["从句"],
                        "modifiers": ["修饰"],
                        "translation": "译文",
                        "grammar": ["语法"],
                    },
                    ensure_ascii=False,
                )
            return json.dumps({"main": "主干"}, ensure_ascii=False)

        with patch("agent_compare.is_configured", return_value=True):
            result = agent_compare.compare(
                self.conn, "sentence", self.sentence_id, generator=generator
            )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["delta"]["structure_score"], 80)
        self.assertGreaterEqual(result["delta"]["term_hits"], 1)

    def test_missing_sentence_raises_lookup(self):
        with self.assertRaises(LookupError):
            agent_compare.compare(self.conn, "sentence", "missing")

    def test_missing_question_raises_lookup(self):
        with self.assertRaises(LookupError):
            agent_compare.compare(self.conn, "option", "missing")

    def test_invalid_kind_raises_value_error(self):
        with self.assertRaises(ValueError):
            agent_compare.compare(self.conn, "passage", self.sentence_id)

    def test_option_material_contains_answer(self):
        with patch("agent_compare.is_configured", return_value=False):
            result = agent_compare.compare(self.conn, "option", self.question_id)
        self.assertEqual(result["kind"], "option")


if __name__ == "__main__":
    unittest.main()