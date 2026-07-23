"""
Small, dependency-free helpers to sanitize free-text user input before it
is stored, e-mailed or sent to a third-party AI provider.
"""
from __future__ import annotations

import html
import re

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def sanitize_text(value: str, *, max_length: int | None = None) -> str:
    """Strip control characters, collapse whitespace and HTML-escape the
    text so it can be safely stored, logged and embedded in HTML e-mails
    without allowing markup/script injection."""
    if value is None:
        return ""

    value = value.strip()
    value = _CONTROL_CHARS_RE.sub("", value)
    value = _MULTI_SPACE_RE.sub(" ", value)
    value = _MULTI_NEWLINE_RE.sub("\n\n", value)
    value = html.escape(value, quote=False)

    if max_length is not None and len(value) > max_length:
        value = value[:max_length].rstrip()

    return value


def sanitize_plain(value: str) -> str:
    """Like sanitize_text but without HTML-escaping - use for values that
    are never rendered as HTML (e.g. log lines, plain-text e-mail bodies)."""
    if value is None:
        return ""
    value = value.strip()
    value = _CONTROL_CHARS_RE.sub("", value)
    value = _MULTI_SPACE_RE.sub(" ", value)
    return value
