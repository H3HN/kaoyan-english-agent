"""LLM 静默失败排查：URL 规范化、错误分类与脱敏。"""
import unittest
from unittest.mock import patch

import llm


class _StatusError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


class LlmErrorHandlingTests(unittest.TestCase):
    def test_normalize_base_url_accepts_both_deepseek_forms(self):
        self.assertEqual(
            llm._normalize_base_url("https://api.deepseek.com"),
            "https://api.deepseek.com/v1",
        )
        self.assertEqual(
            llm._normalize_base_url("https://api.deepseek.com/v1"),
            "https://api.deepseek.com/v1",
        )
        self.assertEqual(
            llm._normalize_base_url("https://api.deepseek.com/v1/"),
            "https://api.deepseek.com/v1",
        )

    def test_classify_error_maps_common_status_codes(self):
        self.assertEqual(
            llm._classify_error(_StatusError(401, "unauthorized"))[0],
            "auth_failed",
        )
        self.assertEqual(
            llm._classify_error(_StatusError(402, "payment required"))[0],
            "insufficient_balance",
        )
        self.assertEqual(
            llm._classify_error(_StatusError(404, "not found"))[0],
            "not_found",
        )
        self.assertEqual(
            llm._classify_error(_StatusError(429, "too many requests"))[0],
            "rate_limited",
        )
        self.assertEqual(
            llm._classify_error(TimeoutError("timed out"))[0],
            "timeout",
        )

    def test_record_error_redacts_api_key(self):
        with patch("llm.API_KEY", "sk-secret-test"):
            llm._record_error(
                "request_failed", "bad key sk-secret-test in request"
            )
            error = llm.last_error()
        self.assertIsNotNone(error)
        self.assertEqual(error["code"], "request_failed")
        self.assertNotIn("sk-secret-test", error["message"])
        self.assertIn("***", error["message"])

    def test_status_exposes_last_error_without_key(self):
        llm._record_error("timeout", "模型响应超时")
        try:
            status = llm.status()
            self.assertIn("llm_last_error", status)
            self.assertEqual(status["llm_last_error"]["code"], "timeout")
            self.assertNotIn("sk-", str(status))
        finally:
            llm._LAST_ERROR.clear()


if __name__ == "__main__":
    unittest.main()