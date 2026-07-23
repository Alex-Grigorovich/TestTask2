"""
Shared pytest fixtures.

Each test gets an isolated `data/` and `logs/` directory (via tmp_path) and
a freshly-built FastAPI app, so tests never interfere with each other or
with the real runtime data on disk. All `lru_cache`d singletons
(settings, repositories, services) are cleared between tests.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def _purge_app_modules() -> None:
    """Force every `app.*` module to be re-imported so module-level state
    (e.g. `settings = get_settings()` in app.main) picks up the env vars
    set for this particular test."""
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "3")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.chdir(tmp_path)

    _purge_app_modules()

    from app.main import app

    with TestClient(app) as client:
        yield client

    _purge_app_modules()


@pytest.fixture()
def valid_contact_payload() -> dict:
    return {
        "name": "Ivan Petrov",
        "phone": "+12025550123",
        "email": "ivan@example.com",
        "comment": "I would like to discuss a freelance project with you, this looks great!",
    }
