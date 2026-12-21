"""JobEval backend application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.routes import cad
from app.core.db import init_db, reset_engine
from app.core.errors import install_exception_handlers
from app.core.ids import new_id
from app.core.logging import configure_logging
from app.core.settings import get_settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(logging.DEBUG if settings.debug else logging.INFO)
    settings.ensure_dirs()
    init_db()
    from app.workers.runner import recover_orphan_runs

    recovered = recover_orphan_runs()
    if recovered:
        logger.warning("Marked %s orphaned run(s) as failed (WORKER_LOST)", recovered)
    logger.info("JobEval backend ready (data dir: %s)", settings.data_dir)
    yield
    reset_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="JobEval",
        version="2.0.0",
        description="Single-screen drawing/CAD quote workspace backend.",
        lifespan=lifespan,
    )
    cors_origins = settings.cors_origins or ["*"]
    # credentials=True is incompatible with allow_origins=["*"]; disable it for wildcard.
    allow_credentials = "*" not in cors_origins

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=allow_credentials,
        # Flutter's web dev server chooses a free localhost port dynamically.
        # Keep configured production origins intact while allowing local HTTP(S)
        # development origins on any port.
        allow_origin_regex=r"^https?://(?:localhost|127\.0\.0\.1)(?::\d+)?$",
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request, call_next):  # noqa: ANN001
        request.state.request_id = f"req_{new_id()[:16]}"
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        return response

    install_exception_handlers(app)
    app.include_router(cad.router, tags=["cad"])
    app.include_router(api_router)

    @app.get("/api/v1/health")
    def health() -> dict:
        return {"status": "ok", "version": "2.0.0"}

    return app


app = create_app()
