"""POST /intake - the single entry point for a new quote (§5.2)."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.api.deps import DbSession
from app.core.errors import AppError, validation_failed
from app.core.ids import new_id
from app.core.settings import get_settings
from app.domain.enums import (
    AssetKind,
    AssetRole,
    AssetStatus,
    ProjectStatus,
    RunStage,
    RunStatus,
    VlmPolicy,
)
from app.domain.models import Asset, Project, Run, RunAsset
from app.domain.schemas import IntakeAsset, IntakeIgnored, IntakeResponse
from app.storage import blobs
from app.storage import files as file_validation
from app.workers.runner import enqueue_run

router = APIRouter()


@router.post("/intake", status_code=202, response_model=IntakeResponse)
async def intake(
    session: DbSession,
    files: list[UploadFile] = File(...),
    name: str | None = Form(None),
    quantity: int = Form(1),
    currency: str | None = Form(None),
    vlm_policy: VlmPolicy = Form(VlmPolicy.AUTO),
    idempotency_key: str | None = Form(None),
) -> IntakeResponse:
    settings = get_settings()
    if not files:
        raise validation_failed("Select at least one file.")
    if len(files) > settings.max_request_files:
        raise validation_failed(
            f"At most {settings.max_request_files} files can be processed at once."
        )
    if quantity < 1 or quantity > 100000:
        raise validation_failed("Quantity must be between 1 and 100000.")

    size_limit = settings.max_file_size_mb * 1024 * 1024
    parsed: list[file_validation.ParsedFile] = []
    ignored: list[IntakeIgnored] = []
    for upload in files:
        filename = upload.filename or "unnamed"
        data = await upload.read()
        if len(data) > size_limit:
            ignored.append(IntakeIgnored(name=filename, reason="FILE_TOO_LARGE"))
            continue
        if not data:
            ignored.append(IntakeIgnored(name=filename, reason="UNSUPPORTED_FILE"))
            continue
        item = file_validation.classify(filename, data)
        if item is None:
            ignored.append(IntakeIgnored(name=filename, reason="UNSUPPORTED_FILE"))
            continue
        if item.kind == AssetKind.ARCHIVE:
            inner_files, inner_ignored = file_validation.extract_archive(data)
            parsed.extend(inner_files)
            ignored.extend(
                IntakeIgnored(name=entry["name"], reason=entry["reason"]) for entry in inner_ignored
            )
        else:
            parsed.append(item)

    usable = [
        item
        for item in parsed
        if item.kind
        in {AssetKind.CAD_STEP, AssetKind.CAD_STL, AssetKind.DRAWING_PDF, AssetKind.DRAWING_DXF}
    ]
    if not usable:
        raise AppError(
            "UNSUPPORTED_FILE",
            "No supported files were provided (expected STEP, STL, PDF, DXF, or ZIP).",
            status_code=422,
            details={"ignored": [entry.model_dump() for entry in ignored]},
        )

    # Idempotency: same key + project name returns the existing run.
    if idempotency_key:
        existing = (
            session.execute(
                select(Run)
                .where(Run.idempotency_key == idempotency_key)
                .order_by(Run.created_at.desc())
                .limit(1)
            )
            .scalars()
            .first()
        )
        if existing is not None:
            project = session.get(Project, existing.project_id)
            if project is not None:
                body = _intake_response(session, project, existing, [], ignored)
                return JSONResponse(status_code=200, content=body.model_dump(mode="json"))

    project = Project(
        id=new_id(), name=(name or stem_of(usable[0].name))[:200], status=ProjectStatus.PROCESSING
    )
    session.add(project)
    session.flush()

    assets: list[Asset] = []
    first_step_done = False
    first_pdf_done = False
    roles: dict[str, AssetRole] = {}
    for item in usable:
        sha = blobs.bytes_sha256(item.data)
        existing_asset = (
            session.execute(
                select(Asset).where(
                    Asset.project_id == project.id,
                    Asset.sha256 == sha,
                    Asset.kind == item.kind,
                )
            )
            .scalars()
            .first()
        )
        if existing_asset is not None:
            assets.append(existing_asset)
        else:
            asset = Asset(
                id=new_id(),
                project_id=project.id,
                kind=item.kind,
                original_name=item.name[:400],
                storage_key=blobs.put_bytes(item.data, sha),
                mime=item.mime,
                extension=item.extension,
                size_bytes=len(item.data),
                sha256=sha,
                status=AssetStatus.VALIDATED,
            )
            session.add(asset)
            assets.append(asset)
        if item.kind in {AssetKind.CAD_STEP, AssetKind.CAD_STL} and not first_step_done:
            roles[assets[-1].id] = AssetRole.AUTHORITY
            first_step_done = True
        elif item.kind in {AssetKind.DRAWING_PDF, AssetKind.DRAWING_DXF} and not first_pdf_done:
            roles[assets[-1].id] = AssetRole.ENVELOPE
            first_pdf_done = True
        else:
            roles.setdefault(assets[-1].id, AssetRole.REFERENCE)
    session.flush()

    run = Run(
        id=new_id(),
        project_id=project.id,
        status=RunStatus.QUEUED,
        stage=RunStage.QUEUED,
        options={
            "quantity": quantity,
            "currency": currency or settings.currency,
            "vlm_policy": str(vlm_policy),
            "idempotency_key": idempotency_key,
            "fake_vlm": settings.fake_vlm,
        },
        idempotency_key=idempotency_key,
    )
    session.add(run)
    session.flush()
    for asset in assets:
        session.add(
            RunAsset(
                run_id=run.id, asset_id=asset.id, role=str(roles.get(asset.id, AssetRole.REFERENCE))
            )
        )
    session.commit()

    enqueue_run(run.id)
    return _intake_response(session, project, run, assets, ignored)


def _intake_response(
    session, project: Project, run: Run, assets: list[Asset], ignored: list[IntakeIgnored]
) -> IntakeResponse:
    if not assets:
        assets = (
            session.execute(select(Asset).where(Asset.project_id == project.id)).scalars().all()
        )
    return IntakeResponse(
        project_id=project.id,
        run_id=run.id,
        assets=[
            IntakeAsset(
                id=asset.id,
                kind=str(asset.kind),
                original_name=asset.original_name,
                size_bytes=asset.size_bytes,
                sha256=asset.sha256,
                status=str(asset.status),
            )
            for asset in assets
        ],
        ignored=ignored,
        stream=f"/api/v1/ws/runs/{run.id}",
    )


def stem_of(filename: str) -> str:
    base = filename.replace("\\", "/").split("/")[-1]
    return base.rsplit(".", 1)[0] or "Project"
