import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings

SENSITIVE_KEYS = {
    "password",
    "hashed_password",
    "token",
    "access_token",
    "secret",
    "secret_key",
    "api_key",
    "groq_api_key",
    "authorization",
}


def redact_sensitive(data: Any) -> Any:
    """Recursively redact sensitive fields before logging."""
    if isinstance(data, dict):
        return {
            k: ("***REDACTED***" if k.lower() in SENSITIVE_KEYS else redact_sensitive(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [redact_sensitive(item) for item in data]
    return data


class StructuredFormatter(logging.Formatter):
    """Structured JSON-line formatter for production observability."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra_data") and isinstance(record.extra_data, dict):
            payload["data"] = redact_sensitive(record.extra_data)
        if record.exc_info and settings.DEBUG:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def setup_logging() -> logging.Logger:
    """Configure standardized structured logging for FactoryMind AI."""
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    if settings.APP_ENV == "production":
        handler.setFormatter(StructuredFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(log_level)

    app_logger = logging.getLogger("factorymind")
    app_logger.setLevel(log_level)
    return app_logger


logger = setup_logging()
