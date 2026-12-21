"""Structured logging with request/run context.

Kept deliberately small: a formatter that injects ``request_id``/``run_id``
when present, configured once at startup. API keys and payloads are never
logged by callers; ``redact`` is available for defensive use.
"""

from __future__ import annotations

import logging
import sys

_CONFIGURED = False


class ContextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        request_id = getattr(record, "request_id", None)
        run_id = getattr(record, "run_id", None)
        prefix = ""
        if run_id:
            prefix += f"[run {run_id}] "
        elif request_id:
            prefix += f"[{request_id}] "
        record.msg = f"{prefix}{record.getMessage()}"
        record.args = ()
        return super().format(record)


def configure_logging(level: int = logging.INFO) -> None:
    """Idempotently configure root logging with the context formatter."""

    global _CONFIGURED
    if _CONFIGURED:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        ContextFormatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Uvicorn loggers duplicate messages through their own handlers.
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    _CONFIGURED = True


def redact(value: str | None, keep: int = 4) -> str:
    """Return a redacted marker for secrets."""

    if not value:
        return "<not set>"
    return f"***{value[-keep:]}" if len(value) > keep else "***"
