"""
Persists every contact-form submission as a JSON-Lines file
(`data/contacts.jsonl`). Append-only by design: it doubles as an audit
trail and as the raw data source the metrics endpoint aggregates over.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from app.repositories.base import JsonlFileStore


class ContactRepository:
    def __init__(self, data_dir: Path) -> None:
        self._store = JsonlFileStore(data_dir / "contacts.jsonl")

    def save(self, record: dict[str, Any]) -> None:
        self._store.append(record)

    def list_all(self, limit: int | None = None) -> list[dict[str, Any]]:
        return self._store.read_all(limit=limit)
