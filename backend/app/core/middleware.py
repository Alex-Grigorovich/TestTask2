"""
HTTP middleware: logs every incoming request (method, path, status code,
duration, client IP, request id) to the access log, and stamps every
response with an `X-Request-ID` header so a request can be traced across
the access log, the application log and any e-mail sent as a result of it.
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import Settings
from app.core.logging import get_access_logger

app_logger = logging.getLogger("app.request")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._access_logger = get_access_logger(settings)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        client_ip = get_client_ip(request)
        started_at = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - started_at) * 1000
            self._access_logger.info(
                "%s %s %s ip=%s status=%s duration_ms=%.2f (unhandled exception, see error.log)",
                request_id,
                request.method,
                request.url.path,
                client_ip,
                500,
                duration_ms,
            )
            raise

        duration_ms = (time.perf_counter() - started_at) * 1000
        response.headers["X-Request-ID"] = request_id
        self._access_logger.info(
            "%s %s %s ip=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            client_ip,
            response.status_code,
            duration_ms,
        )
        return response


def get_client_ip(request: Request) -> str:
    """Resolve the real client IP, honouring reverse-proxy headers.

    Trusts X-Forwarded-For only because this service is expected to sit
    behind a reverse proxy (Render/Railway/nginx). For a stricter setup a
    trusted-proxy allowlist could be added here.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    if request.client:
        return request.client.host
    return "unknown"
