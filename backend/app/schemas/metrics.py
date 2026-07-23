from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class MetricsResponse(BaseModel):
    total_requests: int
    successful_submissions: int
    rate_limited_requests: int
    validation_errors: int
    email_owner_sent: int
    email_user_sent: int
    email_failures: int
    ai_calls_succeeded: int
    ai_calls_fallback: int
    by_sentiment: dict[str, int]
    by_category: dict[str, int]
    by_day: dict[str, int]
    last_submission_at: str | None
    extra: dict[str, Any] = {}
