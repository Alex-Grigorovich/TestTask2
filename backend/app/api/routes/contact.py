"""
POST /api/contact - the core endpoint of the service.

The route itself only: (1) accepts a validated `ContactRequest`, (2)
resolves the client IP, (3) delegates everything else to `ContactService`,
(4) turns the result into an HTTP response. All business logic, error
translation and side effects live in the service/repository layers.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import get_client_ip_dep, get_contact_service
from app.schemas.contact import ContactRequest, ContactResponse
from app.services.contact_service import ContactService

router = APIRouter(tags=["Contact"])


@router.post(
    "/contact",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit the contact form",
    description=(
        "Validates the submitted contact form, runs an AI sentiment/category "
        "analysis on the comment (with an automatic heuristic fallback if the "
        "AI provider is unavailable), stores the submission, and sends an "
        "e-mail notification to the site owner plus a confirmation copy to "
        "the visitor. Protected by a per-IP rate limit."
    ),
    responses={
        422: {"description": "Validation error (invalid name/phone/email/comment)."},
        429: {"description": "Rate limit exceeded - too many submissions from this IP."},
    },
)
def submit_contact(
    payload: ContactRequest,
    request: Request,
    client_ip: str = Depends(get_client_ip_dep),
    contact_service: ContactService = Depends(get_contact_service),
) -> ContactResponse:
    user_agent = request.headers.get("user-agent")
    return contact_service.submit(payload, client_ip=client_ip, user_agent=user_agent)
