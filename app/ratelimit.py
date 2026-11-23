"""Best-effort sliding-window limit, per replica and in memory.

It resets on restart, and each replica counts separately, so with 2 replicas a person can get up
to twice the limit. Pair it with a spend limit on the Claude Console workspace, which is the real
cap. Move it to the database when the platform has one.
"""
import time
from collections import deque


class HourlyLimiter:
    def __init__(self, per_hour: int, window: float = 3600.0):
        self.per_hour = per_hour
        self.window = window
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        q = self._hits.setdefault(key, deque())
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.per_hour:
            return False
        q.append(now)
        self._prune(now)
        return True

    def _prune(self, now: float) -> None:
        # Drop people with no hits in the window so the dict doesn't grow forever.
        if len(self._hits) > 1000:
            for k in [k for k, q in self._hits.items() if not q or now - q[-1] > self.window]:
                del self._hits[k]
