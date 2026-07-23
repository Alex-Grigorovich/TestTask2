"""
Orchestrates the full contact-form use case:

    request -> (validation already done by Pydantic) -> rate limit check
    -> sanitize -> AI analysis (with fallback) -> persist -> send e-mails
    (owner + user, best-effort) -> update metrics -> build response

This is the only place that coordinates the other services/repositories,
keeping the API layer a thin adapter and each collaborator focused on one
responsibility (single-responsibility + dependency inversion).
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from app.core.config import Settings
from app.repositories.contact_repository import ContactRepository
from app.repositories.metrics_repository import MetricsRepository
from app.schemas.contact import (
    AIInsights,
    ContactRequest,
    ContactResponse,
    ContactResponseData,
    EmailDeliveryStatus,
)
from app.services.ai_service import AIService
from app.services.email_service import EmailService
from app.services.rate_limiter import RateLimiterService
from app.utils.sanitization import sanitize_plain, sanitize_text

logger = logging.getLogger("app.contact")


class ContactService:
    def __init__(
        self,
        settings: Settings,
        rate_limiter: RateLimiterService,
        ai_service: AIService,
        email_service: EmailService,
        contact_repository: ContactRepository,
        metrics_repository: MetricsRepository,
    ) -> None:
        self._settings = settings
        self._rate_limiter = rate_limiter
        self._ai_service = ai_service
        self._email_service = email_service
        self._contact_repository = contact_repository
        self._metrics_repository = metrics_repository

    def submit(self, payload: ContactRequest, *, client_ip: str, user_agent: str | None) -> ContactResponse:
        self._metrics_repository.increment("total_requests")

        # 1. Rate limiting - raises RateLimitExceededError (-> 429) if exceeded.
        self._rate_limiter.check_and_register(client_ip)

        # 2. Sanitize free-text fields before storing / e-mailing / sending to AI.
        sanitized = payload.model_copy(
            update={
                "name": sanitize_plain(payload.name),
                "comment": sanitize_text(payload.comment, max_length=2000),
            }
        )

        # 3. AI analysis - never raises, always returns a usable result.
        analysis = self._ai_service.analyze(sanitized.comment)
        if analysis.used_fallback:
            self._metrics_repository.increment("ai_calls_fallback")
        else:
            self._metrics_repository.increment("ai_calls_succeeded")

        ai_insights = AIInsights(
            sentiment=analysis.sentiment,
            category=analysis.category,
            confidence=analysis.confidence,
            used_fallback=analysis.used_fallback,
            summary=analysis.summary,
        )

        # 4. Persist the submission (audit trail) before attempting delivery,
        #    so a lead is never lost even if e-mail sending fails afterwards.
        submission_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        self._contact_repository.save(
            {
                "id": submission_id,
                "created_at": created_at,
                "name": sanitized.name,
                "phone": sanitized.phone,
                "email": str(sanitized.email),
                "comment": sanitized.comment,
                "client_ip": client_ip,
                "user_agent": user_agent,
                "ai_insights": ai_insights.model_dump(),
            }
        )

        # 5. Send e-mails - best effort, never fails the request.
        owner_notified = self._safe_send(
            lambda: self._email_service.send_owner_notification(sanitized, ai_insights, submission_id),
            context="owner notification",
        )
        user_confirmed = self._safe_send(
            lambda: self._email_service.send_user_confirmation(sanitized),
            context="user confirmation",
        )

        self._metrics_repository.increment("email_owner_sent", 1 if owner_notified else 0)
        self._metrics_repository.increment("email_user_sent", 1 if user_confirmed else 0)
        self._metrics_repository.record_submission(
            sentiment=ai_insights.sentiment.value,
            category=ai_insights.category.value,
        )

        logger.info(
            "Contact submission %s processed: sentiment=%s category=%s owner_notified=%s user_confirmed=%s",
            submission_id,
            ai_insights.sentiment.value,
            ai_insights.category.value,
            owner_notified,
            user_confirmed,
        )

        return ContactResponse(
            message="Thank you! Your message has been received.",
            data=ContactResponseData(
                submission_id=submission_id,
                ai_insights=ai_insights,
                email_status=EmailDeliveryStatus(
                    owner_notified=owner_notified,
                    user_confirmed=user_confirmed,
                ),
            ),
        )

    def _safe_send(self, action, *, context: str) -> bool:
        try:
            return action()
        except Exception:
            logger.exception("Failed to send %s - continuing without failing the request.", context)
            self._metrics_repository.increment("email_failures")
            return False
