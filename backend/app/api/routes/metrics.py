"""GET /api/metrics - aggregated, file-backed statistics about contact-form usage."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_metrics_repository
from app.repositories.metrics_repository import MetricsRepository
from app.schemas.metrics import MetricsResponse

router = APIRouter(tags=["Metrics"])

_FALLBACK_DEFAULTS = {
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


@router.get(
    "/metrics",
    response_model=MetricsResponse,
    summary="Contact-form usage statistics",
    description="Returns aggregated counters (submissions, rate limiting, AI fallback rate, e-mail delivery) computed from the file-based storage.",
)
def get_metrics(repository: MetricsRepository = Depends(get_metrics_repository)) -> MetricsResponse:
    snapshot = repository.snapshot()
    known_fields = set(MetricsResponse.model_fields.keys()) - {"extra"}
    extra = {key: value for key, value in snapshot.items() if key not in known_fields}
    values = {field: snapshot.get(field, _FALLBACK_DEFAULTS.get(field)) for field in known_fields}
    return MetricsResponse(**values, extra=extra)
