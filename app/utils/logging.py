"""Structured JSON logging helpers for API and validation events."""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime

DEFAULT_SERVICE_NAME = "hyperscaler-fleet-validator"


class JsonFormatter(logging.Formatter):
    """Render log records as JSON for easier ingestion."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "service": getattr(record, "service", os.getenv("SERVICE_NAME", DEFAULT_SERVICE_NAME)),
            "cluster_id": getattr(record, "cluster_id", None),
            "event": getattr(record, "event", record.getMessage()),
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key.startswith("_") or key in payload or key in {"args", "msg"}:
                continue
            if key in {
                "name",
                "levelname",
                "levelno",
                "pathname",
                "filename",
                "module",
                "exc_info",
                "exc_text",
                "stack_info",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
            }:
                continue
            payload[key] = value
        return json.dumps(payload, default=str)


def configure_logging() -> logging.Logger:
    """Configure the application logger once and return it."""

    logger = logging.getLogger("hyperscaler_fleet_validator")
    if logger.handlers:
        return logger

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    logger.propagate = False
    return logger


def log_event(
    logger: logging.Logger,
    *,
    level: int,
    event: str,
    cluster_id: str | None = None,
    **fields,
) -> None:
    """Log a structured event."""

    logger.log(level, event, extra={"event": event, "cluster_id": cluster_id, **fields})
