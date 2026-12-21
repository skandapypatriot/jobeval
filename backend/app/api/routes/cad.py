"""Binary CAD model delivery endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from email.utils import format_datetime

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import DbSession
from app.cad.cache import cached_file_sha256, ensure_cached_glb
from app.cad.converter import ConversionError, ConversionOptions, source_format_for_path
from app.core.errors import AppError
from app.domain.enums import AssetKind
from app.domain.models import Asset, Project, Run, RunAsset
from app.storage import blobs

router = APIRouter()
versioned_router = APIRouter()

GLB_MEDIA_TYPE = "model/gltf-binary"


@router.get("/api/projects/{project_id}/model.glb")
@versioned_router.get("/projects/{project_id}/model.glb")
def project_model(
    project_id: str,
    request: Request,
    session: DbSession,
) -> Response:
    """Serve the project's CAD authority as a cacheable binary glTF model."""

    project = session.get(Project, project_id)
    if project is None:
        raise AppError("NOT_FOUND", f"Project {project_id} was not found.", status_code=404)
    asset = _find_cad_authority(project.id, session)
    if asset is None:
        raise AppError(
            "MODEL_NOT_FOUND",
            "This project does not contain a CAD model.",
            status_code=404,
        )

    try:
        source_format = source_format_for_path(asset.original_name)
    except Exception as exc:
        raise AppError(
            "MODEL_NOT_FOUND",
            "The project CAD asset has an unsupported format.",
            status_code=404,
        ) from exc

    try:
        cached = ensure_cached_glb(
            project_id=project.id,
            asset_id=asset.id,
            source_sha256=asset.sha256,
            source_path=blobs.blob_path(asset.storage_key),
            source_format=source_format,
            options=ConversionOptions(),
        )
    except ConversionError as exc:
        raise AppError(
            "MODEL_CONVERSION_FAILED",
            "The CAD model could not be converted to GLB.",
            status_code=422,
            details={"reason": str(exc)},
        ) from exc
    except Exception as exc:
        raise AppError(
            "MODEL_CONVERSION_FAILED",
            "The CAD model could not be prepared for delivery.",
            status_code=500,
            details={"reason": str(exc)},
        ) from exc

    path = cached.path
    stat = path.stat()
    digest = str(cached.metadata.get("sha256", ""))
    if len(digest) != 64:
        digest = cached_file_sha256(path)
    etag = f'"{digest}"'
    last_modified = format_datetime(datetime.fromtimestamp(stat.st_mtime, tz=UTC), usegmt=True)
    headers = {
        "ETag": etag,
        "Last-Modified": last_modified,
        "Cache-Control": "public, max-age=3600, must-revalidate",
        "Accept-Ranges": "bytes",
        "content-disposition": f'inline; filename="{_safe_filename(project.name)}.glb"',
    }

    request_etags = {
        candidate.strip()
        for candidate in request.headers.get("if-none-match", "").split(",")
        if candidate.strip()
    }
    if "*" in request_etags or etag in request_etags:
        return Response(status_code=304, headers=headers)
    if request.method == "HEAD":
        headers["Content-Length"] = str(stat.st_size)
        return Response(status_code=200, media_type=GLB_MEDIA_TYPE, headers=headers)
    return FileResponse(
        path,
        media_type=GLB_MEDIA_TYPE,
        filename=f"{_safe_filename(project.name)}.glb",
        content_disposition_type="inline",
        headers=headers,
    )


@router.head("/api/projects/{project_id}/model.glb")
@versioned_router.head("/projects/{project_id}/model.glb")
def project_model_head(
    project_id: str,
    request: Request,
    session: DbSession,
) -> Response:
    """Return the same validators and headers as GET without a response body."""

    return project_model(project_id, request, session)


def _find_cad_authority(project_id: str, session: Session) -> Asset | None:
    """Find the authority assigned by the latest run, then fall back to CAD assets."""

    asset_id = (
        session.execute(
            select(RunAsset.asset_id)
            .join(Run, Run.id == RunAsset.run_id)
            .where(
                Run.project_id == project_id,
                RunAsset.role == "authority",
                RunAsset.asset_id.in_(
                    select(Asset.id).where(
                        Asset.project_id == project_id,
                        Asset.kind.in_([AssetKind.CAD_STEP, AssetKind.CAD_STL]),
                    )
                ),
            )
            .order_by(Run.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    if asset_id:
        asset = session.get(Asset, asset_id)
        if asset is not None:
            return asset

    return (
        session.execute(
            select(Asset)
            .where(
                Asset.project_id == project_id,
                Asset.kind.in_([AssetKind.CAD_STEP, AssetKind.CAD_STL]),
            )
            .order_by(Asset.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )


def _safe_filename(value: str) -> str:
    cleaned = "".join(
        character if character.isalnum() or character in "-_" else "-" for character in value
    )
    return (cleaned.strip("-") or "model")[:80]


__all__ = ["GLB_MEDIA_TYPE", "router", "versioned_router"]
