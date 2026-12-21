"""WebSocket per-run event stream with snapshot + resume-by-sequence."""

from __future__ import annotations

import asyncio
import contextlib

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.events import event_bus
from app.domain.models import Run, RunEvent

router = APIRouter()


@router.websocket("/ws/runs/{run_id}")
async def run_socket(websocket: WebSocket, run_id: str) -> None:
    from app.core.db import session_factory

    await websocket.accept()
    factory = session_factory()
    session = factory()
    after_seq = 0

    try:
        run = session.get(Run, run_id)
        if run is None:
            await websocket.send_json(
                {"type": "error", "payload": {"code": "RUN_NOT_FOUND", "message": "Unknown run."}}
            )
            await websocket.close(code=4404)
            return

        # Resume support: client sends {"type":"resume","after_seq":N} first.
        try:
            raw = await asyncio.wait_for(websocket.receive_text(), timeout=0.75)
            parsed = _safe_json(raw)
            if parsed and parsed.get("type") == "resume":
                after_seq = int(parsed.get("after_seq", 0))
        except (TimeoutError, asyncio.IncompleteReadError):
            pass
        except Exception:
            pass

        # Snapshot from DB events after `after_seq`.
        rows = (
            session.execute(
                select(RunEvent)
                .where(RunEvent.run_id == run_id, RunEvent.seq > after_seq)
                .order_by(RunEvent.seq)
                .limit(1000)
            )
            .scalars()
            .all()
        )
        await websocket.send_json(
            {
                "type": "snapshot",
                "seq": rows[-1].seq if rows else after_seq,
                "payload": {
                    "run_id": run_id,
                    "status": str(run.status),
                    "stage": str(run.stage),
                    "progress": run.progress,
                    "message": run.message,
                    "replayed": len(rows),
                },
            }
        )
        for row in rows:
            await websocket.send_json(
                {
                    "seq": row.seq,
                    "ts": row.ts,
                    "type": row.type,
                    "level": row.level,
                    "payload": row.payload,
                }
            )
        last_seq = rows[-1].seq if rows else after_seq

        # Live subscription.
        bus = event_bus()
        queue = bus.subscribe(run_id)
        try:
            while True:
                # Drain new DB events (fallback if the bus missed anything).
                session.expire_all()
                fresh = (
                    session.execute(
                        select(RunEvent)
                        .where(RunEvent.run_id == run_id, RunEvent.seq > last_seq)
                        .order_by(RunEvent.seq)
                        .limit(200)
                    )
                    .scalars()
                    .all()
                )
                for row in fresh:
                    await websocket.send_json(
                        {
                            "seq": row.seq,
                            "ts": row.ts,
                            "type": row.type,
                            "level": row.level,
                            "payload": row.payload,
                        }
                    )
                    last_seq = row.seq
                if fresh:
                    run = session.get(Run, run_id)
                    if run is not None and run.finished_at is not None:
                        await websocket.send_json(
                            {"type": "done", "payload": {"status": str(run.status)}}
                        )
                        break

                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                except TimeoutError:
                    continue
                if event.seq <= last_seq:
                    continue
                await websocket.send_json(event.as_dict())
                last_seq = event.seq
                if event.type == "done":
                    break
        finally:
            bus.unsubscribe(run_id, queue)
    except WebSocketDisconnect:
        pass
    except Exception:  # pragma: no cover - transport errors
        with contextlib.suppress(Exception):
            await websocket.close()
    finally:
        session.close()


def _safe_json(raw: str) -> dict | None:
    import json

    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else None
    except Exception:
        return None
