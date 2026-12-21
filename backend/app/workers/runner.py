"""Bounded in-process run runner.

``ThreadPoolExecutor(max_workers=2)`` executes runs; each run opens its own
DB session. The run row is committed *before* enqueueing so the worker can
see it (SQLite). Cancellation is cooperative: the orchestrator polls
``cancel_requested`` at checkpoints.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from app.core.db import session_factory
from app.core.settings import get_settings

logger = logging.getLogger(__name__)

_executor_lock = threading.Lock()
_executor = None
_inflight: set[str] = set()
_inflight_lock = threading.Lock()


def _get_executor():
    global _executor
    with _executor_lock:
        if _executor is None:
            from concurrent.futures import ThreadPoolExecutor

            _executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="run")
        return _executor


def enqueue_run(run_id: str) -> None:
    """Submit a run for execution (idempotent per process)."""

    with _inflight_lock:
        if run_id in _inflight:
            return
        _inflight.add(run_id)

    def _execute() -> None:
        from app.analysis.orchestrator import execute_run

        try:
            execute_run(run_id, session_factory())
        except Exception:  # pragma: no cover - execute_run records failures itself
            logger.exception("Run %s crashed outside the orchestrator", run_id)
        finally:
            with _inflight_lock:
                _inflight.discard(run_id)

    _get_executor().submit(_execute)
    return None


def recover_orphan_runs() -> int:
    """Mark runs stuck in running/queued (no live executor) as failed.

    Called at startup; a single-process app cannot have runs executing across
    restarts, so anything not inflight was interrupted by a crash.
    """

    from sqlalchemy import select

    from app.domain.enums import RunStatus
    from app.domain.models import Run

    factory = session_factory()
    session = factory()
    try:
        with _inflight_lock:
            live = set(_inflight)
        rows = (
            session.execute(
                select(Run).where(Run.status.in_([RunStatus.RUNNING, RunStatus.QUEUED]))
            )
            .scalars()
            .all()
        )
        recovered = 0
        for run in rows:
            if run.id in live:
                continue
            run.status = RunStatus.FAILED
            run.error_code = "WORKER_LOST"
            run.error_message = "The server restarted while the run was executing."
            run.finished_at = None
            recovered += 1
        session.commit()
        return recovered
    finally:
        session.close()


def data_dir_ready() -> Path:
    settings = get_settings()
    settings.ensure_dirs()
    return settings.data_dir
