"""GET /api/health - liveness/readiness probe with dependency diagnostics."""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_settings_dep
from app.core.config import Settings
from app.schemas.health import DependencyStatus, HealthResponse

router = APIRouter(tags=["Health"])

APP_VERSION = "1.0.0"


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Reports overall service status plus the state of each optional dependency (AI provider, SMTP, file storage).",
)
def health_check(request: Request, settings: Settings = Depends(get_settings_dep)) -> HealthResponse:
    dependencies: list[DependencyStatus] = []

    storage_ok, storage_detail = _check_storage(settings)
    dependencies.append(
        DependencyStatus(
            name="file_storage",
            status="ok" if storage_ok else "degraded",
            detail=storage_detail,
        )
    )

    dependencies.append(
        DependencyStatus(
            name="ai_provider",
            status="ok" if settings.ai_enabled else "disabled",
            detail="OpenAI configured" if settings.ai_enabled else "No OPENAI_API_KEY set - using heuristic fallback",
        )
    )

    dependencies.append(
        DependencyStatus(
            name="email_smtp",
            status="ok" if settings.email_enabled else "disabled",
            detail="SMTP configured" if settings.email_enabled else "SMTP not configured - emails will only be logged",
        )
    )

    overall_status = "ok" if storage_ok else "degraded"
    start_time = getattr(request.app.state, "start_time", time.monotonic())

    return HealthResponse(
        status=overall_status,
        version=APP_VERSION,
        environment=settings.app_env,
        uptime_seconds=round(time.monotonic() - start_time, 2),
        dependencies=dependencies,
    )


def _check_storage(settings: Settings) -> tuple[bool, str]:
    try:
        probe_path = settings.data_path / ".health_probe"
        probe_path.write_text("ok", encoding="utf-8")
        probe_path.unlink(missing_ok=True)
        return True, "Read/write check passed"
    except OSError as exc:
        return False, f"Read/write check failed: {exc}"
