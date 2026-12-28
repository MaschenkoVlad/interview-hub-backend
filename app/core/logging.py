"""Structured application logs with an explicit field allowlist."""

import json
import logging
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
                "level": record.levelname,
                "event": record.getMessage(),
                "requestId": getattr(record, "request_id", None),
                "method": getattr(record, "method", None),
                "route": getattr(record, "route", None),
                "statusCode": getattr(record, "status_code", None),
                "durationMs": getattr(record, "duration_ms", None),
                "errorCode": getattr(record, "error_code", None),
            }
        )


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("interview_hub")
    logger.handlers = [handler]
    logger.setLevel(level)
    logger.propagate = False
