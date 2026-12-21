import contextvars
import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any, Dict


request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default="-"
)

_SECRET_PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9_-]{10,}"),
    re.compile(r"github_pat_[A-Za-z0-9_-]{10,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"),
]


def _redact(text: str) -> str:
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


class StructuredJsonFormatter(logging.Formatter):
    """Formats logs as single-line JSON with request ID and secret redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_ctx.get(),
            "message": _redact(record.getMessage()),
        }
        # Attach optional structured fields passed via `extra={...}`
        for key in (
            "method",
            "path",
            "status_code",
            "duration_ms",
            "llm_latency_ms",
            "prompt_tokens",
            "completion_tokens",
            "total_tokens",
            "model",
            "user_id",
            "document_id",
            "chunk_count",
            "retrieved_count",
            "error_type",
        ):
            val = getattr(record, key, None)
            if val is not None:
                payload[key] = val

        if record.exc_info:
            payload["exception"] = _redact(self.formatException(record.exc_info))

        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredJsonFormatter())
    root.addHandler(handler)

    # Quiet noisy third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
