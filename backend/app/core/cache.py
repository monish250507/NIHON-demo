from __future__ import annotations

import time
from typing import Any, Dict, Optional, Tuple


class Cache:
    """In-memory TTL cache with the same interface a Redis backend would have."""

    def __init__(self) -> None:
        self._d: Dict[str, Tuple[float, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        item = self._d.get(key)
        if not item:
            return None
        exp, val = item
        if exp < time.time():
            self._d.pop(key, None)
            return None
        return val

    def set(self, key: str, val: Any, ttl: int) -> None:
        self._d[key] = (time.time() + ttl, val)

    def delete(self, key: str) -> None:
        self._d.pop(key, None)

    def incr_window(self, key: str, window_s: int) -> int:
        """Fixed-window counter; returns the new count."""
        now = time.time()
        exp, n = self._d.get(key, (0.0, 0))
        if exp < now:
            exp, n = now + window_s, 0
        n += 1
        self._d[key] = (exp, n)
        return n

    def clear(self) -> None:
        self._d.clear()


cache = Cache()
