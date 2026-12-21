"""In-process run event bus.

Every run event is (a) persisted to ``run_events`` by the orchestrator and
(b) broadcast to in-memory subscriber queues consumed by the WebSocket route.
Sequence numbers are allocated per run by the DB; the bus only fans out.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any


@dataclass
class RunEvent:
    """A single run event as delivered over WS and stored for replay."""

    seq: int
    ts: str
    type: str  # stage|drawing.page|cad.progress|artifact|estimate|log|done|snapshot
    level: str = "INFO"  # DEBUG|INFO|WARN|ERROR
    payload: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "ts": self.ts,
            "type": self.type,
            "level": self.level,
            "payload": self.payload,
        }


class EventBus:
    """Fan-out of run events to subscriber queues, capped to avoid floods."""

    MAX_QUEUE = 2000

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[RunEvent]]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the main event loop so worker threads can publish."""

        self._loop = loop

    def subscribe(self, run_id: str) -> asyncio.Queue[RunEvent]:
        queue: asyncio.Queue[RunEvent] = asyncio.Queue(maxsize=self.MAX_QUEUE)
        self._subscribers[run_id].add(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue[RunEvent]) -> None:
        self._subscribers[run_id].discard(queue)
        if not self._subscribers[run_id]:
            self._subscribers.pop(run_id, None)

    def publish_to(self, run_id: str, event: RunEvent) -> None:
        """Deliver an event to every subscriber of one run (never blocks)."""

        for queue in list(self._subscribers.get(run_id, ())):
            self._offer(queue, event)

    def _offer(self, queue: asyncio.Queue[RunEvent], event: RunEvent) -> None:
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            # Drop the oldest half to keep recent events flowing.
            for _ in range(queue.maxsize // 2):
                with contextlib_suppress():
                    queue.get_nowait()
            with contextlib_suppress():
                queue.put_nowait(event)


class contextlib_suppress:
    """Minimal suppress context to avoid importing contextlib everywhere."""

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type, exc, tb) -> bool:
        return True


_bus: EventBus | None = None


def event_bus() -> EventBus:
    global _bus
    if _bus is None:
        _bus = EventBus()
    return _bus
