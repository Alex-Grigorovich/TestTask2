"""
Centralised application configuration.

Everything is read from environment variables (see .env.example). Using
pydantic-settings gives us type-checked, fail-fast configuration: the app
will refuse to start if a required value has the wrong type, and every
other module gets a single, cached `Settings` instance via `get_settings()`.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application -----------------------------------------------------
    app_env: str = "development"
    app_name: str = "Developer Landing Backend"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    cors_origins: str = "http://localhost:8000"

    # --- Logging -----------------------------------------------------------
    log_level: str = "INFO"
    log_dir: str = "logs"
    log_max_bytes: int = 1_048_576
    log_backup_count: int = 5

    # --- Storage -----------------------------------------------------------
    data_dir: str = "data"

    # --- Rate limiting -------------------------------------------------------
    rate_limit_max_requests: int = 5
    rate_limit_window_seconds: int = 600

    # --- AI (OpenAI) ---------------------------------------------------------
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_timeout_seconds: int = 8
    openai_max_retries: int = 1

    # --- SMTP / e-mail ---------------------------------------------------------
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_use_tls: bool = True
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str = "no-reply@example.com"
    smtp_from_name: str = "Developer Portfolio"
    smtp_timeout_seconds: int = 10

    owner_email: str = "owner@example.com"
    site_name: str = "Developer Portfolio"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"prod", "production"}

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def data_path(self) -> Path:
        path = Path(self.data_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def log_path(self) -> Path:
        path = Path(self.log_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def ai_enabled(self) -> bool:
        return bool(self.openai_api_key)

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)


@lru_cache
def get_settings() -> Settings:
    """Return a cached singleton so we parse the environment only once."""
    return Settings()
