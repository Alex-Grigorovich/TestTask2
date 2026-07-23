"""
Aggregated, file-backed statistics for `GET /api/metrics`.

Rather than recomputing aggregates from the full contacts log on every
request, counters are updated incrementally as events happen (a new
submission, a rate-limit block, an AI fallback, an e-mail failure) and
persisted to `data/metrics.json`. This keeps the metrics endpoint O(1)
regardless of how many submissions have accumulated.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from app.repositories.base import JsonFileStore

_DEFAULT_METRICS: dict[str, Any] = {
    "total_requests": 0,
    "successful_submissions": 0,
    "rate_limited_requests": 0,
    "validation_errors": 0,
    "email_owner_sent": 0,
    "email_user_sent": 0,
    "email_failures": 0,
    "ai_calls_succeeded": 0,
    "ai_calls_fallback": 0,
    "by_sentiment": {},
    "by_category": {},
    "by_day": {},
    "last_submission_at": None,
}


class MetricsRepository:
    def __init__(self, data_dir: Path) -> None:
        self._store = JsonFileStore(data_dir / "metrics.json", default=_DEFAULT_METRICS)

    def snapshot(self) -> dict[str, Any]:
        return self._store.read()

    def increment(self, field: str, amount: int = 1) -> None:
        def _mutate(data: dict) -> dict:
            data[field] = data.get(field, 0) + amount
            return data

        self._store.update(_mutate)

    def record_submission(self, *, sentiment: str, category: str) -> None:
        today = dt.date.today().isoformat()

        def _mutate(data: dict) -> dict:
            data["successful_submissions"] = data.get("successful_submissions", 0) + 1
            data["by_sentiment"][sentiment] = data.get("by_sentiment", {}).get(sentiment, 0) + 1
            data["by_category"][category] = data.get("by_category", {}).get(category, 0) + 1
            data["by_day"][today] = data.get("by_day", {}).get(today, 0) + 1
            data["last_submission_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
            return data

        self._store.update(_mutate)
