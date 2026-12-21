"""Projects: CRUD-lite + the workspace aggregate (§5.3) - one bootstrap call."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DbSession, ProjectPath, latest_run
from app.core.ids import new_id
from app.core.time import iso, utcnow
from app.domain.models import Asset, DrawingDoc, DrawingPage, Estimate, Project, Run
from app.domain.schemas import (
    AssetSummary,
    CadSlice,
    ComparisonSlice,
    ConfidenceDoc,
    ConfidenceFactor,
    ConfidencePenalty,
    Discrepancy,
    DrawingSlice,
    DrawingSummaryCounts,
    ErrorBody,
    EstimateLine,
    EstimateSlice,
    EstimateTotals,
    FeatureSummary,
    PageSummary,
    ProjectSummary,
    RunState,
    TitleBlockSummary,
    Warn,
    WorkspaceResponse,
)

router = APIRouter()


@router.post("/projects", status_code=201)
def create_project(session: DbSession, name: str = "Untitled") -> dict:
    project = Project(id=new_id(), name=name[:200] or "Untitled")
    session.add(project)
    session.commit()
    return {"id": project.id, "name": project.name, "status": project.status}


@router.get("/projects")
def list_projects(session: DbSession) -> dict:
    rows = (
        session.execute(select(Project).order_by(Project.created_at.desc()).limit(50))
        .scalars()
        .all()
    )
    return {
        "schema_version": 1,
        "items": [
            {"id": p.id, "name": p.name, "status": p.status, "created_at": iso(p.created_at)}
            for p in rows
        ],
    }


@router.get("/projects/{project_id}", response_model=ProjectSummary)
def get_project(project: ProjectPath) -> ProjectSummary:
    return ProjectSummary(
        id=project.id, name=project.name, status=project.status, created_at=iso(project.created_at)
    )


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project: ProjectPath, session: DbSession) -> None:
    session.delete(project)
    session.commit()


@router.get("/projects/{project_id}/workspace", response_model=WorkspaceResponse)
def workspace(
    project: ProjectPath, session: DbSession, run_id: str | None = None
) -> WorkspaceResponse:
    run = session.get(Run, run_id) if run_id else latest_run(project, session)
    assets = session.execute(select(Asset).where(Asset.project_id == project.id)).scalars().all()

    response = WorkspaceResponse(
        project=ProjectSummary(
            id=project.id,
            name=project.name,
            status=project.status,
            created_at=iso(project.created_at),
        ),
        assets=[
            AssetSummary(
                id=a.id,
                kind=str(a.kind),
                original_name=a.original_name,
                size_bytes=a.size_bytes,
                sha256=a.sha256,
            )
            for a in assets
        ],
        run_events_url=f"/api/v1/ws/runs/{run.id}" if run else None,
        generated_at=iso(utcnow()),
    )
    if run is None:
        return response

    response.active_run = RunState(
        id=run.id,
        status=str(run.status),
        stage=str(run.stage),
        progress=round(run.progress, 4),
        started_at=iso(run.started_at),
        finished_at=iso(run.finished_at),
        message=run.message,
        error=ErrorBody(
            code=run.error_code, message=run.error_message or "The run failed.", retryable=True
        )
        if run.error_code
        else None,
    )

    drawing_rows = (
        session.execute(
            select(DrawingDoc).where(DrawingDoc.run_id == run.id).order_by(DrawingDoc.created_at)
        )
        .scalars()
        .all()
    )
    if drawing_rows:
        doc_row = drawing_rows[-1]
        page_rows = (
            session.execute(
                select(DrawingPage)
                .where(DrawingPage.run_id == run.id, DrawingPage.asset_id == doc_row.asset_id)
                .order_by(DrawingPage.page_no)
            )
            .scalars()
            .all()
        )
        response.drawing = _drawing_slice(doc_row, page_rows)

    cad_rows = run.cad_docs
    if cad_rows:
        response.cad = _cad_slice(cad_rows[-1])

    fusion_rows = run.fusions
    if fusion_rows:
        response.comparison = _comparison_slice(fusion_rows[-1].data or {})

    estimate_rows = (
        session.execute(
            select(Estimate)
            .where(Estimate.project_id == project.id)
            .order_by(Estimate.created_at.desc())
        )
        .scalars()
        .all()
    )
    if estimate_rows:
        response.estimate = _estimate_slice(estimate_rows[0], len(estimate_rows))
        response.active_run.basis = estimate_rows[0].basis
        response.confidence = _confidence_doc(estimate_rows[0])
    return response


# --- Slice builders -----------------------------------------------------------


def _drawing_slice(row: DrawingDoc, page_rows: list[DrawingPage]) -> DrawingSlice:
    doc = row.data or {}
    pages = doc.get("pages", [])
    counts = {"dimensions": 0, "notes": 0, "gdt": 0, "holes": 0}
    materials: list[str] = []
    for page in pages:
        counts["dimensions"] += len(page.get("dimensions", []))
        counts["notes"] += len(page.get("notes", []))
        counts["gdt"] += len(page.get("gdt", []))
        grouped_holes = page.get("hole_groups", [])
        if grouped_holes:
            counts["holes"] += sum(int(group.get("quantity") or 0) for group in grouped_holes)
        else:
            counts["holes"] += sum(
                1 for dimension in page.get("dimensions", []) if dimension.get("kind") == "diameter"
            )
    material = doc.get("material") or {}
    for key in ("name", "spec"):
        value = material.get(key)
        if value and value not in materials:
            materials.append(value)
    title_block = TitleBlockSummary(
        **{
            key: field.get("value")
            for key, field in (doc.get("title_block") or {}).items()
            if isinstance(field, dict) and field.get("value") is not None
        }
    )
    page_summaries: list[PageSummary] = []
    rows_by_no = {page_row.page_no: page_row for page_row in page_rows}
    for page in pages:
        page_no = page.get("page_no")
        page_row = rows_by_no.get(page_no)
        page_summaries.append(
            PageSummary(
                page_no=page_no,
                width_pt=page.get("width_pt", 0.0),
                height_pt=page.get("height_pt", 0.0),
                status=page.get("status", "ok"),
                classification=page.get("classification"),
                image_url=(
                    f"/api/v1/assets/{row.asset_id}/pages/{page_no}/image"
                    if page_row and page_row.image_key
                    else None
                ),
                confidence=page.get("confidence", 0.0),
                counts={
                    "dimensions": len(page.get("dimensions", [])),
                    "hole_groups": len(page.get("hole_groups", [])),
                    "notes": len(page.get("notes", [])),
                    "gdt": len(page.get("gdt", [])),
                },
            )
        )
    return DrawingSlice(
        asset_id=row.asset_id,
        page_count=row.page_count,
        units=row.units,
        units_source=row.units_source,
        confidence=row.confidence,
        parser_version=row.parser_version,
        summary=DrawingSummaryCounts(**counts),
        materials=materials,
        title_block=title_block,
        filename_quantity=doc.get("filename_quantity"),
        bom_quantity=doc.get("bom_quantity"),
        qty_conflict=doc.get("qty_conflict") if isinstance(doc.get("qty_conflict"), dict) else None,
        envelope=doc.get("envelope") if isinstance(doc.get("envelope"), dict) else None,
        pages=page_summaries,
        warnings=[Warn(**w) for w in doc.get("warnings", []) if isinstance(w, dict)],
    )


def _cad_slice(row) -> CadSlice:
    data = row.data or {}
    features = [
        FeatureSummary(
            id=f.get("id", ""),
            type=f.get("type", "other"),
            confidence=f.get("confidence", 0.0),
            diameter_mm=f.get("diameter_mm"),
            depth_mm=f.get("depth_mm"),
            quantity=f.get("quantity", 1),
            axis=f.get("axis"),
            location=f.get("location"),
            review_state=f.get("review_state", "raw"),
        )
        for f in data.get("features", [])
    ]
    geometry = data.get("geometry") if isinstance(data.get("geometry"), dict) else None
    glb_url = data.get("glb_url")
    if not glb_url and geometry:
        glb_url = geometry.get("glb_url") or geometry.get("glbUrl")
    return CadSlice(
        asset_id=row.asset_id,
        units=data.get("units", "mm"),
        units_source=data.get("units_source", "step_header"),
        bbox=data.get("bbox"),
        geometry=geometry,
        volume_mm3=data.get("volume_mm3"),
        surface_area_mm2=data.get("surface_area_mm2"),
        is_valid=bool(data.get("is_valid", True)),
        feature_count=len(features),
        mesh_url=f"/api/v1/runs/{row.run_id}/mesh",
        glb_url=glb_url,
        mesh_truncated=bool((data.get("mesh") or {}).get("truncated")),
        features=features,
        warnings=[Warn(**w) for w in data.get("import_warnings", []) if isinstance(w, dict)],
        error=ErrorBody(code="CAD_FAILED", message=str(data.get("error")), retryable=True)
        if data.get("error")
        else None,
    )


def _comparison_slice(data: dict) -> ComparisonSlice:
    checks = data.get("checks", [])
    return ComparisonSlice(
        **data.get(
            "summary",
            {"matched": 0, "mismatched": 0, "drawing_only": 0, "model_only": 0, "needs_review": 0},
        ),
        discrepancies=[Discrepancy(**c) for c in checks if isinstance(c, dict)],
        warnings=[Warn(**w) for w in data.get("warnings", []) if isinstance(w, dict)],
    )


def _estimate_slice(row: Estimate, history_count: int) -> EstimateSlice:
    data = row.data or {}
    lines = [EstimateLine(**line) for line in data.get("lines", []) if isinstance(line, dict)]
    totals = EstimateTotals(**data.get("totals", {}))
    return EstimateSlice(
        id=row.id,
        basis=row.basis,
        currency=row.currency,
        quantity=data.get("quantity", 1),
        total=row.total,
        subtotal=totals.base,
        confidence=row.confidence,
        lines=lines,
        totals=totals,
        itemized=data.get("itemized", {}) or {},
        per_unit=data.get("per_unit", {}) or {},
        batch=data.get("batch", {}) or {},
        action_items=data.get("action_items", []) or [],
        warnings=[Warn(**w) for w in data.get("warnings", []) if isinstance(w, dict)],
        config_hash=row.config_hash,
        history_count=history_count,
    )


def _confidence_doc(row: Estimate) -> ConfidenceDoc | None:
    payload = row.data or {}
    score = payload.get("confidence_score")
    if score is None:
        return None
    return ConfidenceDoc(
        score=int(score),
        factors=[ConfidenceFactor(**f) for f in payload.get("confidence_factors", [])],
        penalties=[ConfidencePenalty(**p) for p in payload.get("confidence_penalties", [])],
    )
