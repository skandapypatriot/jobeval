"""Shared API dependencies."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import db_session
from app.core.errors import AppError, not_found
from app.domain.models import Asset, Project, Run

DbSession = Annotated[Session, Depends(db_session)]


def get_project(project_id: str, session: DbSession) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise not_found("NOT_FOUND", f"Project {project_id} was not found.")
    return project


def get_run(run_id: str, session: DbSession) -> Run:
    run = session.get(Run, run_id)
    if run is None:
        raise not_found("RUN_NOT_FOUND", f"Run {run_id} was not found.")
    return run


def get_asset(asset_id: str, session: DbSession) -> Asset:
    asset = session.get(Asset, asset_id)
    if asset is None:
        raise not_found("NOT_FOUND", f"Asset {asset_id} was not found.")
    return asset


def latest_run(project: Project, session: Session) -> Run | None:
    return (
        session.execute(
            select(Run).where(Run.project_id == project.id).order_by(Run.created_at.desc()).limit(1)
        )
        .scalars()
        .first()
    )


def require_run(run_id: str, session: Session) -> Run:
    return get_run(run_id, session)


ProjectPath = Annotated[Project, Depends(get_project)]
RunPath = Annotated[Run, Depends(get_run)]
AssetPath = Annotated[Asset, Depends(get_asset)]


__all__ = ["DbSession", "ProjectPath", "RunPath", "AssetPath", "AppError", "latest_run"]
