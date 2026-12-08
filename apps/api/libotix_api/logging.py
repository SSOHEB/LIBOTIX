"""Structured JSON logging with automatic redaction for CT-02 Application API."""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

_REQUEST_ID_CTX: ContextVar[str | None] = ContextVar("libotix_request_id", default=None)

_SENSITIVE_KEY_PARTS = (
    "secret",
    "token",
    "password",
    "authorization",
    "cookie",
    "signature",
    "access_key",
    "credential",
    "private_key",
)

_SENSITIVE_VALUE_PATTERNS = (
    re.compile(
        r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.DOTALL
    ),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{12,}"),
)


def set_log_request_id(request_id: str | None) -> None:
    _REQUEST_ID_CTX.set(request_id)


def get_log_request_id() -> str | None:
    return _REQUEST_ID_CTX.get()


def redact_value(value: Any, *, key: str | None = None) -> Any:
    """Recursively mask sensitive keys and token-shaped strings."""
    if key and any(part in key.lower() for part in _SENSITIVE_KEY_PARTS):
        return "[REDACTED]"
    if isinstance(value, str):
        sanitized = value
        for pattern in _SENSITIVE_VALUE_PATTERNS:
            sanitized = pattern.sub("[REDACTED]", sanitized)
        return sanitized
    if isinstance(value, dict):
        return {str(k): redact_value(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    return value


class RedactingJsonFormatter(logging.Formatter):
    """Emit structured single-line JSON telemetry with secrets stripped."""

    def __init__(self, service: str = "ct-02-api") -> None:
        super().__init__()
        self._service = service

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "service": self._service,
            "severity": record.levelname,
            "logger": record.name,
            "message": redact_value(record.getMessage()),
        }
        request_id = getattr(record, "request_id", None) or get_log_request_id()
        if request_id:
            payload["request_id"] = request_id
        extra_fields = getattr(record, "fields", None)
        if isinstance(extra_fields, dict):
            payload["fields"] = redact_value(extra_fields)
        return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def get_api_logger(name: str = "libotix_api") -> logging.Logger:
    """Return a logger configured with RedactingJsonFormatter once."""
    logger = logging.getLogger(name)
    if not any(isinstance(h.formatter, RedactingJsonFormatter) for h in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(RedactingJsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
