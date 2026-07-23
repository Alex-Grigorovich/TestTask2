"""
Sliding-window rate limiter, backed by `RateLimitRepository` (a JSON file).

Business rule: at most `RATE_LIMIT_MAX_REQUESTS` submissions per
`RATE_LIMIT_WINDOW_SECONDS` per client IP. Kept as its own service (rather
than inline in the controller) so the limiting strategy can be swapped
out (e.g. for Redis) without touching the API layer.
"""
from __future__ import annotations

import logging

from app.core.config import Settings
from app.core.exceptions import RateLimitExceededError
from app.repositories.rate_limit_repository import RateLimitRepository

logger = logging.getLogger("app.rate_limit")


class RateLimiterService:
    def __init__(self, settings: Settings, repository: RateLimitRepository) -> None:
        self._settings = settings
        self._repository = repository

    def check_and_register(self, client_ip: str) -> None:
        window = self._settings.rate_limit_window_seconds
        max_requests = self._settings.rate_limit_max_requests

        count = self._repository.register_and_count(client_ip, window)

        if count > max_requests:
            logger.warning(
                "Rate limit exceeded for ip=%s (%s requests in %ss window, limit=%s)",
                client_ip,
                count,
                window,
                max_requests,
            )
            raise RateLimitExceededError(
                "Too many requests. Please wait before submitting the form again.",
                retry_after_seconds=window,
                details={"limit": max_requests, "window_seconds": window},
            )
