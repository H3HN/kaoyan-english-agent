"""限流：滑动窗口放行/超限与 429 依赖。"""
import unittest
from unittest.mock import patch

from fastapi import HTTPException

import app as api
from rate_limit import SlidingWindowLimiter


class SlidingWindowLimiterTests(unittest.TestCase):
    def test_allows_up_to_threshold_then_blocks(self):
        limiter = SlidingWindowLimiter(2, bypass_test_env=False)
        self.assertTrue(limiter.allow("u", now=100.0))
        self.assertTrue(limiter.allow("u", now=101.0))
        self.assertFalse(limiter.allow("u", now=102.0))

    def test_window_slides_after_sixty_seconds(self):
        limiter = SlidingWindowLimiter(1, bypass_test_env=False)
        self.assertTrue(limiter.allow("u", now=100.0))
        self.assertFalse(limiter.allow("u", now=120.0))
        self.assertTrue(limiter.allow("u", now=161.0))

    def test_zero_disables_limit(self):
        limiter = SlidingWindowLimiter(0)
        for _ in range(100):
            self.assertTrue(limiter.allow("u", now=100.0))

    def test_require_llm_quota_user_raises_429(self):
        limiter = SlidingWindowLimiter(1, bypass_test_env=False)
        with patch.object(api, "LIMITER", limiter):
            api.require_llm_quota_user({"id": 7})
            with self.assertRaises(HTTPException) as caught:
                api.require_llm_quota_user({"id": 7})
        self.assertEqual(caught.exception.status_code, 429)
        self.assertIn("频繁", caught.exception.detail)

    def test_require_llm_quota_ip_raises_429(self):
        class Client:
            host = "203.0.113.9"

        class Request:
            client = Client()

        limiter = SlidingWindowLimiter(1, bypass_test_env=False)
        with patch.object(api, "LIMITER", limiter):
            api.require_llm_quota_ip(Request())
            with self.assertRaises(HTTPException) as caught:
                api.require_llm_quota_ip(Request())
        self.assertEqual(caught.exception.status_code, 429)


if __name__ == "__main__":
    unittest.main()