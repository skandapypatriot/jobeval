"""WebSocket connection manager for real-time project updates."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Dict, List, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections per project."""

    def __init__(self) -> None:
        self.active_connections: Dict[str, List[WebSocket]] = {}
        self._lock = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the server event loop so worker threads can broadcast."""
        self._loop = loop

    def _broadcast_threadsafe(self, project_id: str, message: dict) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(project_id, message), loop)
        except RuntimeError:
            # The loop may be shutting down; real-time updates are best effort.
            pass

    def progress_threadsafe(
        self, project_id: str, stage: str, progress: int, message: str
    ) -> None:
        self._broadcast_threadsafe(
            project_id,
            {
                "type": "progress",
                "stage": stage,
                "progress": max(0, min(100, progress)),
                "message": message,
            },
        )

    def log_threadsafe(
        self, project_id: str, level: str, message: str, source: str = "backend"
    ) -> None:
        self._broadcast_threadsafe(
            project_id,
            {"type": "log", "level": level, "message": message, "source": source},
        )

    def event_threadsafe(self, project_id: str, event_type: str, data: dict) -> None:
        self._broadcast_threadsafe(
            project_id, {"type": "event", "event": event_type, "data": data}
        )

    def event_all_threadsafe(self, event_type: str, data: dict) -> None:
        for project_id in list(self.active_connections.keys()):
            self.event_threadsafe(project_id, event_type, data)

    async def connect(self, project_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            if project_id not in self.active_connections:
                self.active_connections[project_id] = []
            self.active_connections[project_id].append(websocket)
        logger.info(f"WebSocket connected: project={project_id}, total={len(self.active_connections[project_id])}")

    async def disconnect(self, project_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            if project_id in self.active_connections:
                if websocket in self.active_connections[project_id]:
                    self.active_connections[project_id].remove(websocket)
                if not self.active_connections[project_id]:
                    del self.active_connections[project_id]
        logger.info(f"WebSocket disconnected: project={project_id}")

    async def send_personal_message(self, message: dict, websocket: WebSocket) -> None:
        try:
            await websocket.send_text(json.dumps(message))
        except Exception as exc:
            logger.warning(f"Failed to send personal message: {exc}")

    async def broadcast(self, project_id: str, message: dict) -> None:
        """Broadcast message to all connections for a project."""
        if project_id not in self.active_connections:
            return
        dead_connections: Set[WebSocket] = set()
        for connection in self.active_connections[project_id]:
            try:
                await connection.send_text(json.dumps(message))
            except Exception:
                dead_connections.add(connection)
        # Clean up dead connections
        for dead in dead_connections:
            await self.disconnect(project_id, dead)

    async def send_progress(
        self,
        project_id: str,
        stage: str,
        progress: int,
        message: str,
        details: dict | None = None,
    ) -> None:
        """Send progress update to all connections for a project."""
        message = {
            "type": "progress",
            "stage": stage,
            "progress": max(0, min(100, progress)),
            "message": message,
            "details": details or {},
        }
        await self.broadcast(project_id, message)

    async def send_log(self, project_id: str, level: str, message: str, source: str = "backend") -> None:
        """Send log entry to all connections for a project."""
        message = {
            "type": "log",
            "level": level,
            "message": message,
            "source": source,
        }
        await self.broadcast(project_id, message)

    async def send_event(self, project_id: str, event_type: str, data: dict) -> None:
        """Send generic event to all connections for a project."""
        message = {
            "type": "event",
            "event": event_type,
            "data": data,
        }
        await self.broadcast(project_id, message)


manager = ConnectionManager()