"""API router mounting all v1 route modules."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    assets,
    cad,
    drawings,
    estimates,
    intake,
    projects,
    reports,
    runs,
    ws,
)
from app.api.routes import settings as settings_routes

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(intake.router, tags=["intake"])
api_router.include_router(projects.router, tags=["projects"])
api_router.include_router(assets.router, tags=["assets"])
api_router.include_router(runs.router, tags=["runs"])
api_router.include_router(drawings.router, tags=["drawings"])
api_router.include_router(estimates.router, tags=["estimates"])
api_router.include_router(settings_routes.router, tags=["settings"])
api_router.include_router(reports.router, tags=["reports"])
api_router.include_router(cad.versioned_router, tags=["cad"])
api_router.include_router(ws.router, tags=["ws"])
