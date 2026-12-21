"""Run endpoints: get, cancel, rerun, events replay, mesh download."""

from __future__ import annotations

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.api.deps import DbSession, ProjectPath, RunPath
from app.core.errors import not_found
from app.core.ids import new_id
from app.core.time import iso
from app.domain.enums import ProjectStatus, RunStage, RunStatus
from app.domain.models import CadDoc, Run, RunAsset

router = APIRouter()


class RunView(BaseModel):
    id: str
    project_id: str
    status: str
    stage: str
    progress: float
    message: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    options: dict = {}

    model_config = ConfigDict(extra="forbid")


def _view(run: Run) -> RunView:
    return RunView(
        id=run.id,
        project_id=run.project_id,
        status=str(run.status),
        stage=str(run.stage),
        progress=round(run.progress, 4),
        message=run.message,
        error_code=run.error_code,
        error_message=run.error_message,
        started_at=iso(run.started_at),
        finished_at=iso(run.finished_at),
        options=run.options or {},
    )


@router.post("/projects/{project_id}/runs", status_code=202, response_model=RunView)
def create_run(project: ProjectPath, session: DbSession) -> RunView:
    """Re-run analysis for an existing project. Never mutates finished runs."""

    previous = (
        session.execute(
            select(Run).where(Run.project_id == project.id).order_by(Run.created_at.desc()).limit(1)
        )
        .scalars()
        .first()
    )
    if previous is None:
        raise not_found("NOT_FOUND", "The project has no previous run to repeat.")
    run = Run(
        id=new_id(),
        project_id=project.id,
        status=RunStatus.QUEUED,
        stage=RunStage.QUEUED,
        options=dict(previous.options or {}),
    )
    session.add(run)
    session.flush()
    for link in previous.run_assets:
        session.add(RunAsset(run_id=run.id, asset_id=link.asset_id, role=link.role))
    project.status = ProjectStatus.PROCESSING
    session.commit()

    from app.workers.runner import enqueue_run

    enqueue_run(run.id)
    return _view(run)


@router.get("/runs/{run_id}", response_model=RunView)
def get_run(run: RunPath) -> RunView:
    return _view(run)


@router.post("/runs/{run_id}/cancel", response_model=RunView)
def cancel_run(run: RunPath, session: DbSession) -> RunView:
    if run.status in {RunStatus.QUEUED, RunStatus.RUNNING}:
        run.cancel_requested = True
        session.commit()
    return _view(run)


@router.get("/runs/{run_id}/events")
def run_events(
    run: RunPath,
    session: DbSession,
    after_seq: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=2000),
) -> dict:
    from app.domain.models import RunEvent

    rows = (
        session.execute(
            select(RunEvent)
            .where(RunEvent.run_id == run.id, RunEvent.seq > after_seq)
            .order_by(RunEvent.seq)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return {
        "schema_version": 1,
        "run_id": run.id,
        "items": [
            {
                "seq": row.seq,
                "ts": row.ts,
                "type": row.type,
                "level": row.level,
                "payload": row.payload,
            }
            for row in rows
        ],
    }


@router.get("/runs/{run_id}/mesh")
def run_mesh(run: RunPath, session: DbSession) -> Response:
    rows = session.execute(select(CadDoc).where(CadDoc.run_id == run.id)).scalars().all()
    if not rows:
        raise not_found("NOT_FOUND", "This run has no CAD mesh.")
    doc = rows[-1].data or {}
    mesh = doc.get("mesh") or {}
    payload = {
        "schema_version": 1,
        "asset_id": rows[-1].asset_id,
        "units": doc.get("units", "mm"),
        "format": mesh.get("format", "per_face_triangles"),
        "truncated": mesh.get("truncated", False),
        "vertex_count": mesh.get("vertex_count", 0),
        "triangle_count": mesh.get("triangle_count", 0),
        "faces": mesh.get("faces", []),
    }
    import json

    body = json.dumps(payload, separators=(",", ":"))
    import hashlib

    etag = '"' + hashlib.sha1(body.encode()).hexdigest()[:24] + '"'
    return Response(
        content=body,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "private, max-age=3600"},
    )
