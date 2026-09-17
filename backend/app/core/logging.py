"""Structured logging and request-correlation helpers."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar, Token
from datetime import UTC, datetime
from typing import Any


_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_LOG_FIELDS = ("event", "method", "path", "status_code", "duration_ms", "dependency")


def set_request_id(request_id: str) -> Token[str | None]:
    """Attach a request ID to logs emitted within the current context."""

    return _request_id.set(request_id)


def reset_request_id(token: Token[str | None]) -> None:
    """Restore the previous request context after a request finishes."""

    _request_id.reset(token)


def get_request_id() -> str | None:
    """Return the active request ID, if execution is request-scoped."""

    return _request_id.get()


class JsonFormatter(logging.Formatter):
    """Emit compact JSON logs without serializing request content or secrets."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        request_id = get_request_id()
        if request_id:
            payload["request_id"] = request_id

        for field in _LOG_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(log_level: str = "INFO") -> None:
    """Configure process logging once with a structured stdout handler."""

    root_logger = logging.getLogger()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level.upper())

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(logger_name)
        logger.handlers.clear()
        logger.propagate = True
