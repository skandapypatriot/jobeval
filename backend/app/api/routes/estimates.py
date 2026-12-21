"""Estimate endpoints: re-estimate (quantity / checked lines), history."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DbSession, ProjectPath
from app.core.errors import AppError
from app.core.ids import canonical_hash
from app.domain.enums import EstimateBasis
from app.domain.models import CadDoc, DrawingDoc, Estimate, Fusion, Run
from app.domain.schemas import (
    CadDocModel,
    DrawingDocModel,
    EstimateSlice,
    ReestimateResponse,
)
from app.domain.settings_store import get_settings_model
from app.pricing.contracts import EstimateRecalculationRequest

router = APIRouter()


@router.post("/projects/{project_id}/estimate", response_model=ReestimateResponse)
def reestimate(
    project: ProjectPath, request: EstimateRecalculationRequest, session: DbSession
) -> ReestimateResponse:
    """Recompute the quote for the latest completed run with new options."""

    run = (
        session.execute(
            select(Run).where(Run.project_id == project.id).order_by(Run.created_at.desc()).limit(1)
        )
        .scalars()
        .first()
    )
    if run is None:
        raise AppError(
            "ESTIMATE_NOT_READY", "No analysis run exists for this project.", status_code=409
        )
    previous = (
        session.execute(
            select(Estimate)
            .where(Estimate.project_id == project.id)
            .order_by(Estimate.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    if previous is None:
        raise AppError(
            "ESTIMATE_NOT_READY",
            "The analysis has not produced an estimate yet.",
            status_code=409,
        )

    from app.analysis import confidence as confidence_module
    from app.analysis import manufacturing as manufacturing_module
    from app.pricing import estimator as pricing_estimator

    settings = get_settings_model(session)
    payload = previous.data or {}

    cad_doc = session.execute(select(CadDoc).where(CadDoc.run_id == run.id)).scalars().first()
    drawing_rows = (
        session.execute(
            select(DrawingDoc).where(DrawingDoc.run_id == run.id).order_by(DrawingDoc.created_at)
        )
        .scalars()
        .all()
    )
    drawing_row = drawing_rows[-1] if drawing_rows else None

    cad_model = None
    if cad_doc is not None:
        cad_data = dict(cad_doc.data or {})
        cad_data.pop("mesh", None)
        cad_data.pop("topology", None)
        cad_data.pop("units_declaration", None)
        cad_data["asset_id"] = cad_doc.asset_id
        cad_data["import_warnings"] = []
        try:
            cad_model = CadDocModel(**cad_data)
        except Exception:
            cad_model = None
    drawing_model = None
    if drawing_row is not None:
        try:
            drawing_model = DrawingDocModel(**(drawing_row.data or {}))
        except Exception:
            drawing_model = None

    fusion_row = session.execute(select(Fusion).where(Fusion.run_id == run.id)).scalars().first()
    fusion_data = fusion_row.data if fusion_row else None

    bbox = None
    if cad_model is not None and cad_model.bbox is not None:
        bbox = cad_model.bbox.size.model_dump()
    elif payload.get("plan", {}).get("finished_bbox", {}).get("size"):
        bbox = payload["plan"]["finished_bbox"]["size"]
    elif drawing_model is not None:
        bbox = _drawing_envelope(drawing_model)

    basis = str(payload.get("basis") or previous.basis or EstimateBasis.DRAWING)
    plan = payload.get("plan") or manufacturing_module.plan(
        cad_model.features if cad_model else [],
        cad_model,
        min_confidence=settings.advanced.min_feature_confidence,
        basis="cad" if cad_model else "drawing",
    )
    estimate = pricing_estimator.estimate(
        basis=basis,
        bbox_size_mm=bbox,
        material=settings.material,
        pricing=settings.pricing,
        plan=plan,
        quantity=request.quantity,
        included_line_ids=request.included_line_ids,
        included_operation_ids=request.included_operation_ids,
        overrides=request.overrides,
    )
    confidence_doc = confidence_module.compute_confidence(
        drawing=drawing_model,
        cad=cad_model,
        comparison=fusion_data,
        pricing_ready=True,
        material_price_present=estimate["stock"].get("price_per_kg") is not None,
        has_estimate=True,
    )
    override_payload = request.overrides.model_dump(mode="json", exclude_unset=True)
    config_hash = canonical_hash(
        {
            "pricing": settings.pricing.model_dump(mode="json"),
            "material": settings.material.model_dump(mode="json"),
            "advanced": settings.advanced.model_dump(mode="json"),
            "basis": basis,
            "quantity": request.quantity,
            "included_line_ids": request.included_line_ids,
            "included_operation_ids": request.included_operation_ids,
            "overrides": override_payload,
        }
    )
    new_payload = {
        **payload,
        "basis": basis,
        "quantity": request.quantity,
        "lines": [line.model_dump(mode="json") for line in estimate["lines"]],
        "totals": estimate["totals"].model_dump(mode="json"),
        "itemized": estimate["itemized"],
        "per_unit": estimate["per_unit"],
        "batch": estimate["batch"],
        "action_items": estimate["action_items"],
        "stock": estimate["stock"],
        "effective_material": estimate["material"],
        "tolerance": estimate["tolerance"],
        "pricing_overrides": override_payload,
        "warnings": [w.model_dump(mode="json") for w in estimate["warnings"]],
        "confidence_score": confidence_doc.score,
        "confidence_factors": [f.model_dump(mode="json") for f in confidence_doc.factors],
        "confidence_penalties": [p.model_dump(mode="json") for p in confidence_doc.penalties],
        "config_hash": config_hash,
    }
    from app.core.ids import new_id

    row = Estimate(
        id=new_id(),
        project_id=project.id,
        run_id=run.id,
        basis=basis,
        config_hash=config_hash,
        currency=settings.pricing.currency,
        total=estimate["totals"].total,
        confidence=confidence_doc.score / 100.0,
        data=new_payload,
    )
    session.add(row)
    session.commit()

    history_count = (
        session.execute(select(Estimate).where(Estimate.project_id == project.id)).scalars().all()
    )
    estimate_slice_data: dict = {
        "id": row.id,
        "basis": basis,
        "currency": row.currency,
        "quantity": request.quantity,
        "total": row.total,
        "subtotal": estimate["totals"].base,
        "confidence": row.confidence,
        "lines": estimate["lines"],
        "totals": estimate["totals"],
        "warnings": estimate["warnings"],
        "config_hash": config_hash,
        "history_count": len(history_count),
    }
    # The shared EstimateSlice schema is owned by another workstream.  Add
    # these response fields as soon as that schema exposes them, while the
    # persisted Estimate.data always retains them.
    if "itemized" in EstimateSlice.model_fields:
        estimate_slice_data.update(
            {
                "itemized": estimate["itemized"],
                "per_unit": estimate["per_unit"],
                "batch": estimate["batch"],
                "action_items": estimate["action_items"],
            }
        )
    return ReestimateResponse(
        estimate=EstimateSlice(**estimate_slice_data),
        confidence=confidence_doc,
    )


@router.get("/projects/{project_id}/estimate/history")
def estimate_history(project: ProjectPath, session: DbSession) -> dict:
    rows = (
        session.execute(
            select(Estimate)
            .where(Estimate.project_id == project.id)
            .order_by(Estimate.created_at.desc())
        )
        .scalars()
        .all()
    )
    return {
        "schema_version": 1,
        "items": [
            {
                "id": row.id,
                "run_id": row.run_id,
                "basis": row.basis,
                "currency": row.currency,
                "total": row.total,
                "confidence": row.confidence,
                "config_hash": row.config_hash,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
    }


def _drawing_envelope(drawing: DrawingDocModel) -> dict[str, float] | None:
    values = [
        dim.value_mm or (dim.value or 0.0)
        for page in drawing.pages
        for dim in page.dimensions
        if dim.kind == "linear" and (dim.value_mm or dim.value)
    ]
    if not values:
        return None
    top = sorted(values, reverse=True)[:3]
    return {
        "x": top[0],
        "y": top[1] if len(top) > 1 else top[0],
        "z": top[2] if len(top) > 2 else top[0],
    }
