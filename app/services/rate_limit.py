from __future__ import annotations

import threading
import time


class MemoryRateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, list[float]] = {}

    def check(self, key: str, *, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.time()
        with self._lock:
            bucket = [stamp for stamp in self._buckets.get(key, []) if now - stamp < window_seconds]
            allowed = len(bucket) < limit
            if allowed:
                bucket.append(now)
                self._buckets[key] = bucket
                return True, 0

            retry_after = max(1, int(window_seconds - (now - bucket[0])))
            self._buckets[key] = bucket
            return False, retry_after
