"""纯标准库滑动窗口限流。

按用户或 IP 统计最近 60 秒的请求次数；超过阈值返回 False。
测试环境（pytest）默认放行，避免既有单测被误拦；429 行为由显式
``SlidingWindowLimiter(..., bypass_test_env=False)`` 或直接构造实例测试。
"""
from __future__ import annotations

import os
import time
from collections import deque
from threading import Lock


def is_test_env() -> bool:
    return bool(os.getenv("PYTEST_CURRENT_TEST"))


class SlidingWindowLimiter:
    def __init__(self, per_minute: int, *, bypass_test_env: bool = True):
        self.per_minute = max(0, int(per_minute))
        self.window_seconds = 60.0
        self._bypass_test_env = bypass_test_env
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        if self.per_minute <= 0:
            return True
        if self._bypass_test_env and is_test_env():
            return True
        current = time.monotonic() if now is None else now
        cutoff = current - self.window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.per_minute:
                return False
            bucket.append(current)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()