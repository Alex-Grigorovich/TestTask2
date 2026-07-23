"""
Custom application exceptions.

Using a small exception hierarchy lets the global error handler (see
`app.core.error_handlers`) map every failure mode to the right HTTP status
code and a consistent JSON error body, instead of leaking stack traces or
framework-specific errors to the client.
"""
from __future__ import annotations


class AppError(Exception):
    """Base class for all application (business logic) errors."""

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationAppError(AppError):
    """Raised for business-level validation issues (beyond schema validation)."""

    status_code = 422
    error_code = "validation_error"


class RateLimitExceededError(AppError):
    """Raised when a client exceeds the allowed number of requests."""

    status_code = 429
    error_code = "rate_limit_exceeded"

    def __init__(self, message: str, *, retry_after_seconds: int, details: dict | None = None) -> None:
        super().__init__(message, details=details)
        self.retry_after_seconds = retry_after_seconds


class StorageError(AppError):
    """Raised when reading/writing file-based storage fails."""

    status_code = 500
    error_code = "storage_error"


class EmailDeliveryError(AppError):
    """Raised when sending an e-mail fails. Never surfaced to the client
    as a 5xx - the contact service treats it as non-fatal and degrades
    gracefully, but it IS logged with full context."""

    status_code = 502
    error_code = "email_delivery_error"


class AIProviderError(AppError):
    """Raised internally by the AI service when the provider call fails.
    The AI service always catches this itself and falls back to a
    heuristic - it should not normally reach the API layer."""

    status_code = 502
    error_code = "ai_provider_error"
