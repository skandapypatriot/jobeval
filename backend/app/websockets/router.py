"""WebSocket router for real-time project updates."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db_session
from app.models.jobeval import Project
from app.websockets.manager import manager

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket("/ws/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: str,
    token: str | None = Query(None),
    db: Session = Depends(get_db_session),
) -> None:
    """
    WebSocket endpoint for real-time project updates.
    
    Connect with: ws://host:port/api/v1/ws/{project_id}?token={optional}
    
    Messages received:
    - {"type": "ping"} -> responds with {"type": "pong"}
    
    Messages sent:
    - {"type": "progress", "stage": "...", "progress": 0-100, "message": "...", "details": {...}}
    - {"type": "log", "level": "INFO|WARN|ERROR", "message": "...", "source": "backend"}
    - {"type": "event", "event": "...", "data": {...}}
    """
    # Verify project exists
    project = db.get(Project, project_id)
    if project is None:
        await websocket.close(code=4004, reason="Project not found")
        return

    # TODO: Add token authentication if needed
    # For now, allow connection without token for local development

    from app.websockets.manager import manager

    await manager.connect(project_id, websocket)
    try:
        await websocket.send_text(
            '{"type": "connected", "project_id": "' + project_id + '"}'
        )
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                if message.get("type") == "ping":
                    await websocket.send_text('{"type": "pong"}')
            except Exception:
                pass
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.exception(f"WebSocket error for project {project_id}: {exc}")
    finally:
        await manager.disconnect(project_id, websocket)


@router.get("/ws/stats")
async def websocket_stats() -> dict:
    """Get WebSocket connection statistics."""
    from app.websockets.manager import manager
    return {
        "projects_connected": len(manager.active_connections),
        "total_connections": sum(
            len(conns) for conns in manager.active_connections.values()
        ),
        "projects": {
            pid: len(conns) for pid, conns in manager.active_connections.items()
        },
    }