"""
Request/response models for `POST /api/contact`.

Validation lives here (Pydantic) so malformed input never reaches the
service layer - the API layer's only job is to accept a valid,
already-typed `ContactRequest` or reject the call with a 422 before any
business logic runs.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Any

import phonenumbers
from pydantic import BaseModel, EmailStr, Field, field_validator

_NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁёʼ'’\- ]+$")


class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class RequestCategory(str, Enum):
    QUESTION = "question"
    COMPLAINT = "complaint"
    PROPOSAL = "proposal"
    PRAISE = "praise"
    OTHER = "other"


class ContactRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, examples=["Ivan Petrov"])
    phone: str = Field(..., min_length=5, max_length=25, examples=["+1 202 555 0123"])
    email: EmailStr = Field(..., examples=["ivan@example.com"])
    comment: str = Field(..., min_length=5, max_length=2000, examples=["I'd like to discuss a freelance project."])

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be empty.")
        if not _NAME_RE.match(value):
            raise ValueError("Name may only contain letters, spaces, hyphens and apostrophes.")
        return re.sub(r"\s{2,}", " ", value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        value = value.strip()
        try:
            parsed = phonenumbers.parse(value, None)
        except phonenumbers.NumberParseException as exc:
            raise ValueError(
                "Phone number must be a valid number in international format, e.g. +15551234567."
            ) from exc
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("Phone number is not a valid, dialable number.")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Comment must not be empty.")
        return value


class AIInsights(BaseModel):
    sentiment: Sentiment
    category: RequestCategory
    confidence: float = Field(ge=0.0, le=1.0)
    used_fallback: bool
    summary: str | None = None


class EmailDeliveryStatus(BaseModel):
    owner_notified: bool
    user_confirmed: bool


class ContactResponseData(BaseModel):
    submission_id: str
    ai_insights: AIInsights
    email_status: EmailDeliveryStatus


class ContactResponse(BaseModel):
    success: bool = True
    message: str
    data: ContactResponseData


class ContactSubmissionRecord(BaseModel):
    """Internal representation persisted to storage - includes fields we
    never return to the client (raw IP, user agent) for audit purposes."""

    id: str
    created_at: str
    name: str
    phone: str
    email: str
    comment: str
    client_ip: str
    user_agent: str | None = None
    ai_insights: dict[str, Any]
    email_status: dict[str, Any]
