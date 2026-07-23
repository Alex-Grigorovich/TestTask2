from __future__ import annotations

from pydantic import BaseModel


class DependencyStatus(BaseModel):
    name: str
    status: str  # "ok" | "degraded" | "disabled"
    detail: str | None = None


class HealthResponse(BaseModel):
    status: str  # "ok" | "degraded"
    version: str
    environment: str
    uptime_seconds: float
    dependencies: list[DependencyStatus]
