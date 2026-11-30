"""In-memory sliding-window rate limiter (per process). Use Redis for multi-server deployments."""
import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, max_events: int, per_seconds: int):
        self.max_events = max_events
        self.per_seconds = per_seconds
        self._events: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._events[key]
            while q and now - q[0] > self.per_seconds:
                q.popleft()
            if len(q) >= self.max_events:
                return False
            q.append(now)
            return True

    def reset(self):
        with self._lock:
            self._events.clear()
