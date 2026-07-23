"""
Application entry point: builds the FastAPI app, wires up middleware,
CORS, global error handlers, routers, static frontend hosting and the
OpenAPI/Swagger documentation.
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import contact, health, metrics
from app.core.config import get_settings
from app.core.error_handlers import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestLoggingMiddleware

settings = get_settings()
configure_logging(settings)
logger = logging.getLogger("app.startup")

_FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.start_time = time.monotonic()
    logger.info(
        "Starting %s (env=%s) | AI enabled=%s | Email enabled=%s",
        settings.app_name,
        settings.app_env,
        settings.ai_enabled,
        settings.email_enabled,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    description=(
        "Backend API for a developer's landing/portfolio page. Provides a "
        "contact form endpoint with validation, AI-powered sentiment & "
        "category analysis (with graceful fallback), e-mail notifications, "
        "file-based rate limiting, structured logging and usage metrics."
    ),
    version="1.0.0",
    lifespan=lifespan,
    contact={"name": settings.site_name},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware, settings=settings)

register_error_handlers(app)

app.include_router(contact.router, prefix="/api")
app.include_router(health.router, prefix="/api")
app.include_router(metrics.router, prefix="/api")

# Serve the static landing page (frontend/) at the root, if it exists.
# Declared last so it never shadows the /api/* routes above.
if _FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")
