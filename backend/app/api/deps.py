"""
FastAPI dependency providers.

Every service/repository is constructed once (via `lru_cache`) and reused
across requests through FastAPI's `Depends` mechanism - this is the
composition root of the application's dependency graph.
"""
from __future__ import annotations

from functools import lru_cache

from fastapi import Request

from app.core.config import Settings, get_settings
from app.core.middleware import get_client_ip
from app.repositories.contact_repository import ContactRepository
from app.repositories.metrics_repository import MetricsRepository
from app.repositories.rate_limit_repository import RateLimitRepository
from app.services.ai_service import AIService
from app.services.contact_service import ContactService
from app.services.email_service import EmailService
from app.services.rate_limiter import RateLimiterService


@lru_cache
def get_contact_repository() -> ContactRepository:
    return ContactRepository(get_settings().data_path)


@lru_cache
def get_metrics_repository() -> MetricsRepository:
    return MetricsRepository(get_settings().data_path)


@lru_cache
def get_rate_limit_repository() -> RateLimitRepository:
    return RateLimitRepository(get_settings().data_path)


@lru_cache
def get_ai_service() -> AIService:
    return AIService(get_settings())


@lru_cache
def get_email_service() -> EmailService:
    return EmailService(get_settings())


@lru_cache
def get_rate_limiter_service() -> RateLimiterService:
    return RateLimiterService(get_settings(), get_rate_limit_repository())


@lru_cache
def get_contact_service() -> ContactService:
    return ContactService(
        settings=get_settings(),
        rate_limiter=get_rate_limiter_service(),
        ai_service=get_ai_service(),
        email_service=get_email_service(),
        contact_repository=get_contact_repository(),
        metrics_repository=get_metrics_repository(),
    )


def get_settings_dep() -> Settings:
    return get_settings()


def get_client_ip_dep(request: Request) -> str:
    return get_client_ip(request)
