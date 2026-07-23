from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.exceptions import RateLimitExceededError
from app.repositories.rate_limit_repository import RateLimitRepository
from app.services.rate_limiter import RateLimiterService


def _build_service(tmp_path, max_requests: int = 2, window_seconds: int = 60) -> RateLimiterService:
    settings = Settings(
        rate_limit_max_requests=max_requests,
        rate_limit_window_seconds=window_seconds,
        data_dir=str(tmp_path),
        _env_file=None,
    )
    repository = RateLimitRepository(tmp_path)
    return RateLimiterService(settings, repository)


def test_allows_requests_under_the_limit(tmp_path):
    service = _build_service(tmp_path, max_requests=2)
    service.check_and_register("1.2.3.4")
    service.check_and_register("1.2.3.4")  # 2nd request, still within limit


def test_blocks_requests_over_the_limit(tmp_path):
    service = _build_service(tmp_path, max_requests=2)
    service.check_and_register("1.2.3.4")
    service.check_and_register("1.2.3.4")
    with pytest.raises(RateLimitExceededError):
        service.check_and_register("1.2.3.4")


def test_different_ips_are_tracked_independently(tmp_path):
    service = _build_service(tmp_path, max_requests=1)
    service.check_and_register("1.1.1.1")
    service.check_and_register("2.2.2.2")  # different IP, should not raise
