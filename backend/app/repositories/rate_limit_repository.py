"""
File-backed storage for the sliding-window rate limiter: a single JSON
file mapping `client_ip -> [unix_timestamps...]` of recent requests.
Persisting to disk (instead of an in-memory dict) means the limit survives
a service restart, per the task's "file caching" suggestion.
"""
from __future__ import annotations

import time
from pathlib import Path

from app.repositories.base import JsonFileStore


class RateLimitRepository:
    def __init__(self, data_dir: Path) -> None:
        self._store = JsonFileStore(data_dir / "rate_limit.json", default={})

    def register_and_count(self, key: str, window_seconds: int) -> int:
        """Record a new hit for `key` and return the number of hits within
        the trailing `window_seconds`, pruning older timestamps as it goes."""
        now = time.time()
        cutoff = now - window_seconds

        def _mutate(data: dict) -> dict:
            timestamps = [t for t in data.get(key, []) if t >= cutoff]
            timestamps.append(now)
            data[key] = timestamps
            # Opportunistically prune other keys so the file doesn't grow forever.
            for other_key in list(data.keys()):
                if other_key != key:
                    pruned = [t for t in data[other_key] if t >= cutoff]
                    if pruned:
                        data[other_key] = pruned
                    else:
                        del data[other_key]
            return data

        new_data = self._store.update(_mutate)
        return len(new_data.get(key, []))

    def count(self, key: str, window_seconds: int) -> int:
        cutoff = time.time() - window_seconds
        data = self._store.read()
        return len([t for t in data.get(key, []) if t >= cutoff])
