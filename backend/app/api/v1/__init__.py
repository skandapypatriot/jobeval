"""JobEval API v1 routes."""

from fastapi import APIRouter

from app.api.v1.jobeval import router as jobeval_router
from app.api.v1.config import router as config_router
from app.websockets.router import router as websocket_router

router = APIRouter()
router.include_router(jobeval_router)
router.include_router(config_router)
router.include_router(websocket_router)

__all__ = ["router"]
