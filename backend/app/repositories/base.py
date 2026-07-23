"""
Shared helpers for the file-based repositories.

The task explicitly allows the file system (JSON / text files) instead of a
database, so every repository in this package persists its state as a JSON
file under `DATA_DIR`. To keep writes safe against concurrent requests in
the same process we serialise access with a per-file `threading.Lock` and
write atomically (write to a temp file, then `os.replace`) so a crash or a
concurrent read never observes a half-written file.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

from app.core.exceptions import StorageError

logger = logging.getLogger("app.storage")

_locks_guard = threading.Lock()
_file_locks: dict[str, threading.Lock] = {}


def _lock_for(path: Path) -> threading.Lock:
    key = str(path.resolve())
    with _locks_guard:
        if key not in _file_locks:
            _file_locks[key] = threading.Lock()
        return _file_locks[key]


class JsonFileStore:
    """Thread-safe read/modify/write access to a single JSON file."""

    def __init__(self, path: Path, default: Any) -> None:
        self.path = path
        self._default = default
        self._lock = _lock_for(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def read(self) -> Any:
        with self._lock:
            return self._read_unlocked()

    def _read_unlocked(self) -> Any:
        if not self.path.exists():
            return json.loads(json.dumps(self._default))
        try:
            with self.path.open("r", encoding="utf-8") as fh:
                content = fh.read().strip()
                if not content:
                    return json.loads(json.dumps(self._default))
                return json.loads(content)
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Failed to read %s, using default value: %s", self.path, exc)
            return json.loads(json.dumps(self._default))

    def write(self, data: Any) -> None:
        with self._lock:
            self._write_unlocked(data)

    def _write_unlocked(self, data: Any) -> None:
        tmp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            with tmp_path.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2, default=str)
            os.replace(tmp_path, self.path)
        except OSError as exc:
            logger.error("Failed to write %s: %s", self.path, exc)
            raise StorageError(f"Could not persist data to {self.path.name}") from exc

    def update(self, mutator) -> Any:
        """Read, mutate in place via `mutator(data) -> data`, write back and
        return the new value - all while holding the lock, so read-modify-
        write is atomic with respect to other threads in this process."""
        with self._lock:
            data = self._read_unlocked()
            new_data = mutator(data)
            self._write_unlocked(new_data)
            return new_data


class JsonlFileStore:
    """Append-only JSON-Lines file (one JSON object per line) - well suited
    for logs / submissions where we only ever append and later stream-read."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = _lock_for(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: dict) -> None:
        with self._lock:
            try:
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            except OSError as exc:
                logger.error("Failed to append to %s: %s", self.path, exc)
                raise StorageError(f"Could not persist record to {self.path.name}") from exc

    def read_all(self, limit: int | None = None) -> list[dict]:
        with self._lock:
            if not self.path.exists():
                return []
            records: list[dict] = []
            try:
                with self.path.open("r", encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            records.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
            except OSError as exc:
                logger.error("Failed to read %s: %s", self.path, exc)
                return []
            if limit is not None:
                return records[-limit:]
            return records
