"""Run orchestration: the drawing/cad/fusion/estimate state machine (§6)."""

from __future__ import annotations

import inspect
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.analysis import confidence as confidence_module
from app.analysis import fusion as fusion_module
from app.analysis import manufacturing as manufacturing_module
from app.analysis.cad import features as cad_features
from app.analysis.cad import geometry as cad_geometry
from app.analysis.cad import step as cad_step
from app.analysis.cad import tessellate as cad_tessellate
from app.analysis.drawing import pipeline as drawing_pipeline
from app.cad.cache import ensure_cached_glb
from app.cad.converter import ConversionOptions, source_format_for_path
from app.cad.importer import import_cad
from app.cad.mesh import load_stl_mesh, mesh_counts
from app.cad.metrics import metrics_from_brep, metrics_from_mesh
from app.core.errors import AppError, RunCancelled
from app.core.events import EventBus
from app.core.events import RunEvent as RunEventMessage
from app.core.time import iso, utcnow
from app.domain.enums import (
    AssetKind,
    EstimateBasis,
    RunStage,
    RunStatus,
)
from app.domain.models import (
    Asset,
    CadDoc,
    DrawingDoc,
    DrawingPage,
    Estimate,
    Fusion,
    Project,
    Run,
    RunAsset,
)
from app.domain.models import RunEvent as RunEventRow
from app.domain.schemas import CadDocModel, DrawingDocModel
from app.domain.settings_store import get_ai_runtime
from app.pricing import estimator as pricing_estimator
from app.storage import blobs

logger = logging.getLogger(__name__)

STAGE_WEIGHTS = {
    RunStage.INGESTING: 0.05,
    RunStage.DRAWING: 0.45,
    RunStage.CAD: 0.30,
    RunStage.FUSION: 0.08,
    RunStage.ESTIMATE: 0.12,
}


class RunContext:
    """Mutable per-run state owned by the orchestrator thread."""

    def __init__(self, session: Session, run: Run, project: Project) -> None:
        self.session = session
        self.run = run
        self.project = project
        self._stage_base = 0.0
        self._stage_weight = 0.0
        self._last_emit = 0.0

    @property
    def run_id(self) -> str:
        return self.run.id

    def cancel_requested(self) -> bool:
        self.session.refresh(self.run)
        return bool(self.run.cancel_requested)

    def checkpoint(self) -> None:
        if self.cancel_requested():
            raise RunCancelled()

    def set_stage(self, stage: RunStage, message: str | None = None) -> None:
        self.run.stage = stage
        self._stage_base = sum(
            weight
            for completed, weight in STAGE_WEIGHTS.items()
            if _stage_order(completed) < _stage_order(stage)
        )
        self._stage_weight = STAGE_WEIGHTS.get(stage, 0.0)
        self._progress(self._stage_base, message or str(stage))
        self.emit("stage", stage=str(stage), progress=round(self.run.progress, 4), message=message)

    def intra_stage(self, fraction: float, message: str | None = None) -> None:
        fraction = max(0.0, min(1.0, fraction))
        self._progress(self._stage_base + self._stage_weight * fraction, message)

    def _progress(self, value: float, message: str | None = None) -> None:
        value = max(0.0, min(1.0, value))
        if value >= self.run.progress:
            self.run.progress = value
        if message is not None:
            self.run.message = message

    def emit(
        self,
        event_type: str,
        level: str = "INFO",
        seq: int | None = None,
        **payload: Any,
    ) -> RunEventMessage:
        payload.setdefault("run_id", self.run_id)
        row = RunEventRow(
            run_id=self.run_id,
            ts=iso(utcnow()) or "",
            level=level,
            type=event_type,
            payload=payload,
        )
        self.session.add(row)
        self.session.flush()
        event = RunEventMessage(
            seq=row.seq, ts=row.ts, type=event_type, level=level, payload=payload
        )
        _bus().publish_to(self.run_id, event)
        return row

    def warn(self, code: str, message: str) -> None:
        self.emit("log", level="WARN", code=code, message=message)


def _stage_order(stage: RunStage) -> int:
    order = list(RunStage)
    return order.index(stage)


_bus_cache: EventBus | None = None


def _bus() -> EventBus:
    global _bus_cache
    from app.core.events import event_bus

    if _bus_cache is None:
        _bus_cache = event_bus()
    return _bus_cache


# --- Entry point ---------------------------------------------------------------


def execute_run(run_id: str, factory: sessionmaker) -> None:
    """Run one analysis end-to-end. Executed on a worker thread."""

    session = factory()
    try:
        _execute(session, factory, run_id)
        session.commit()
    except Exception as exc:
        session.rollback()
        _fail(session, run_id, exc)
        session.commit()
    finally:
        session.close()


def _execute(session: Session, session_maker: sessionmaker, run_id: str) -> None:
    run = session.get(Run, run_id)
    if run is None:
        raise AppError("RUN_NOT_FOUND", f"Run {run_id} does not exist.", status_code=404)
    project = session.get(Project, run.project_id)
    if project is None:
        raise AppError("RUN_NOT_FOUND", "The run's project no longer exists.", status_code=404)
    context = RunContext(session, run, project)
    run.status = RunStatus.RUNNING
    run.started_at = utcnow()
    context.set_stage(RunStage.INGESTING, "Preparing assets")
    session.commit()

    asset_rows = list(session.execute(select(RunAsset).where(RunAsset.run_id == run_id)).scalars())
    assets = {row.asset_id: session.get(Asset, row.asset_id) for row in asset_rows}
    authority_id = next((row.asset_id for row in asset_rows if row.role == "authority"), None)
    authority = assets.get(authority_id) if authority_id else None
    if authority is None:
        authority = next(
            (
                asset
                for asset in assets.values()
                if asset and asset.kind in {AssetKind.CAD_STEP, AssetKind.CAD_STL}
            ),
            None,
        )
    envelope = next(
        (
            a
            for a in assets.values()
            if a and a.kind in {AssetKind.DRAWING_PDF, AssetKind.DRAWING_DXF}
        ),
        None,
    )

    drawing_result: drawing_pipeline.DrawingResult | None = None
    cad_result: dict[str, Any] | None = None
    drawing_error: Exception | None = None
    cad_error: Exception | None = None

    def run_drawing() -> None:
        nonlocal drawing_result, drawing_error
        inner = session_maker()
        try:
            drawing_result = _drawing_stage(inner, context, run, envelope)
            inner.commit()
        except Exception as exc:  # noqa: BLE001 - recorded as stage failure
            inner.rollback()
            drawing_error = exc
            logger.warning("Drawing stage failed for run %s: %s", run_id, exc)
        finally:
            inner.close()

    def run_cad() -> None:
        nonlocal cad_result, cad_error
        inner = session_maker()
        try:
            cad_result = _cad_stage(inner, context, run, authority)
            inner.commit()
        except Exception as exc:  # noqa: BLE001
            inner.rollback()
            cad_error = exc
            logger.warning("CAD stage failed for run %s: %s", run_id, exc)
        finally:
            inner.close()

    context.set_stage(RunStage.DRAWING, "Analyzing drawing and CAD model")
    session.commit()
    if envelope:
        run_drawing()
    if authority:
        run_cad()

    session.refresh(run)
    context.checkpoint()

    drawing_doc = None
    cad_doc: dict[str, Any] | None = None
    cad_model = None
    if drawing_result is not None:
        drawing_doc = _persist_drawing_doc(session, run, envelope, drawing_result)
    if cad_result is not None:
        cad_doc = _persist_cad_doc(session, run, authority, cad_result)
        cad_model = _cad_doc_to_model(cad_doc)
    elif authority is not None and cad_result is None:
        pass

    # --- Fusion -----------------------------------------------------------------
    fusion_data: dict[str, Any] | None = None
    if drawing_doc is not None or cad_model is not None:
        context.set_stage(RunStage.FUSION, "Comparing CAD and drawing")
        session.commit()
        fusion_data = fusion_module.fuse(
            fusion_module.FusionInputs(drawing=drawing_doc, cad=cad_model)
        )
        fusion_row = Fusion(id=_new_id(), run_id=run.id, data=fusion_data)
        session.merge(fusion_row)
        summary = fusion_data.get("summary", {})
        context.emit("artifact", kind="fusion", ready=True, summary=summary)
        session.commit()

    # --- Estimate -----------------------------------------------------------------
    context.set_stage(RunStage.ESTIMATE, "Pricing")
    session.commit()
    estimate_payload, confidence_doc = _estimate_stage(
        session, context, run, drawing_doc, cad_model, fusion_data
    )
    if estimate_payload is None:
        status = RunStatus.FAILED
        run.error_code = "ESTIMATE_NOT_READY"
        run.error_message = "No usable analysis basis was produced."
        context.emit("log", level="ERROR", code="ESTIMATE_NOT_READY", message=run.error_message)
    elif drawing_error is not None or cad_error is not None:
        status = RunStatus.PARTIAL
    else:
        status = RunStatus.COMPLETED

    if drawing_error is not None:
        _attach_stage_error(context, "drawing", drawing_error)
    if cad_error is not None:
        _attach_stage_error(context, "cad", cad_error)

    run.status = status
    run.stage = RunStage.DONE
    run.progress = 1.0
    run.finished_at = utcnow()
    run.message = {
        RunStatus.COMPLETED: "Quote ready",
        RunStatus.PARTIAL: "Completed with warnings - see panel details",
        RunStatus.FAILED: "Analysis failed",
    }.get(status)
    project.status = {
        RunStatus.COMPLETED: "ready",
        RunStatus.PARTIAL: "partial",
        RunStatus.FAILED: "failed",
    }.get(status, "failed")
    context.emit(
        "done",
        status=str(status),
        total=estimate_payload.get("totals", {}).get("total") if estimate_payload else None,
        confidence=confidence_doc.score if confidence_doc else None,
    )
    session.commit()


def _attach_stage_error(context: RunContext, stage: str, error: Exception) -> None:
    code = getattr(error, "code", None) or "STAGE_FAILED"
    message = getattr(error, "message", None) or str(error)
    context.emit("log", level="ERROR", code=code, stage=stage, message=message)
    context.emit("stage_error", stage=stage, code=code, message=message, retryable=True)


def _new_id() -> str:
    from app.core.ids import new_id

    return new_id()


# --- Stage implementations --------------------------------------------------------


def _drawing_stage(
    session: Session, context: RunContext, run: Run, envelope: Asset | None
) -> drawing_pipeline.DrawingResult | None:
    if envelope is None:
        return None
    context.checkpoint()
    ai = get_ai_runtime(session)
    from app.domain.enums import VlmPolicy

    policy = run.option("vlm_policy", "auto")
    try:
        policy_enum = VlmPolicy(policy)
    except ValueError:
        policy_enum = VlmPolicy.AUTO
    fake = context.run.option("fake_vlm", False)
    progress = {"done": 0, "total": 0}

    def emit_progress(event_type: str, **payload: Any) -> None:
        if event_type == "drawing.page":
            progress["done"] += 1
            total = max(progress["total"], payload.get("page_no", 0))
            progress["total"] = max(total, progress["total"])
            if progress["total"]:
                context.intra_stage(
                    progress["done"] / progress["total"],
                    f"Page {progress['done']} / {progress['total']}",
                )
        context.emit(event_type, **payload)

    analysis_options: dict[str, Any] = {
        "pdf_path": blobs.blob_path(envelope.storage_key),
        "asset_id": envelope.id,
        "sha256": envelope.sha256,
        "ai": ai,
        "vlm_policy": policy_enum,
        "emit": emit_progress,
        "cancel_check": context.cancel_requested,
        "fake_vlm": fake,
    }
    # The drawing pipeline added an optional source filename for quantity and
    # BOM reconciliation.  Keep compatibility with an older worker module.
    if "original_filename" in inspect.signature(drawing_pipeline.analyze_drawing).parameters:
        analysis_options["original_filename"] = envelope.original_name
    result = drawing_pipeline.analyze_drawing(**analysis_options)
    return result


def _persist_drawing_doc(
    session: Session, run: Run, envelope: Asset | None, result: drawing_pipeline.DrawingResult
) -> drawing_pipeline.DrawingDocModel | None:
    if envelope is None:
        return None
    for record in result.pages:
        image_key = None
        if record.image_png:
            image_sha = blobs.bytes_sha256(record.image_png)
            image_key = blobs.put_bytes(record.image_png, f"page-{image_sha}")
        session.merge(
            DrawingPage(
                id=_new_id(),
                run_id=run.id,
                asset_id=envelope.id,
                page_no=record.page_no,
                width_pt=record.width_pt,
                height_pt=record.height_pt,
                rotation=record.rotation,
                image_key=image_key,
                image_width_px=record.image_width_px,
                image_height_px=record.image_height_px,
                text_chars=record.text_chars,
                vector_paths=record.vector_paths,
                classification=record.classification,
                status=record.status,
                text_json={},
                vlm_json=record.vlm_raw,
                data=record.doc.model_dump(mode="json"),
                confidence=record.confidence,
            )
        )
    doc = result.doc
    session.merge(
        DrawingDoc(
            id=_new_id(),
            run_id=run.id,
            asset_id=envelope.id,
            parser_version=doc.parser_version,
            model=None,
            page_count=len(doc.pages),
            units=doc.units,
            units_source=doc.units_source,
            confidence=doc.confidence,
            data=doc.model_dump(mode="json"),
        )
    )
    return doc


def _cad_stage(
    session: Session, context: RunContext, run: Run, authority: Asset | None
) -> dict[str, Any] | None:
    if authority is None:
        return None
    context.checkpoint()
    advanced = context.run.option("advanced", {}) or {}
    deflection = float(advanced.get("mesh_deflection", 0.25))
    angle = float(advanced.get("mesh_angle", 0.35))
    min_confidence = float(advanced.get("min_feature_confidence", 0.5))

    path = blobs.blob_path(authority.storage_key)
    source_format = source_format_for_path(Path(authority.original_name))
    import_warnings: list[dict[str, Any]] = []
    shape = None
    converter_mesh = None
    features: list[dict[str, Any]] = []

    context.emit("cad.progress", step="importing")
    if source_format in {"step", "iges"}:
        imported = import_cad(path, source_format)
        shape = imported.shape
        units = imported.units
        context.emit("cad.progress", step="measuring")
        metrics = _brep_metrics(shape, units)
        legacy_low, legacy_high = cad_geometry.bbox_of(shape)
        low = legacy_low
        high = legacy_high
        counts = cad_geometry.count_all(shape)
        valid = cad_step.is_valid(shape)

        context.emit("cad.progress", step="features")
        recognition = cad_features.recognize_features(
            shape, conversion_factor=units["conversion_factor"]
        )
        for raw in recognition["features"]:
            extra = raw.get("extra_dimensions") or {}
            features.append(
                {
                    "id": raw["id"],
                    "type": raw["type"],
                    "confidence": raw["confidence"],
                    "diameter_mm": raw.get("diameter_mm"),
                    "depth_mm": raw.get("depth_mm"),
                    "quantity": 1,
                    "axis": raw.get("axis"),
                    "location": raw.get("location"),
                    "accessibility": raw.get("accessibility"),
                    "evidence": raw.get("evidence", {}),
                    "review_state": "raw",
                    "subtype": None,
                    "through": bool(raw.get("through")),
                    "extra": extra,
                }
            )
        context.emit("cad.progress", step="tessellating")
        native_deflection = deflection / max(float(units["conversion_factor"]), 1e-12)
        mesh = cad_tessellate.tessellate(shape, native_deflection, angle)
        units_source = "step_header" if source_format == "step" else "iges_header"
    elif source_format == "stl":
        converter_mesh = load_stl_mesh(path)
        units = _assumed_stl_units()
        context.emit("cad.progress", step="measuring")
        metrics = _mesh_metrics(converter_mesh, units)
        mesh_minimum = converter_mesh.vertices.min(axis=0)
        mesh_maximum = converter_mesh.vertices.max(axis=0)
        bbox = _normalized_bbox(
            metrics,
            {"x": float(mesh_minimum[0]), "y": float(mesh_minimum[1]), "z": float(mesh_minimum[2])},
            {"x": float(mesh_maximum[0]), "y": float(mesh_maximum[1]), "z": float(mesh_maximum[2])},
            1.0,
        )
        low = bbox["min"]
        high = bbox["max"]
        body_count = int(getattr(converter_mesh, "body_count", 1) or 1)
        counts = {
            "solids": body_count,
            "shells": 0,
            "faces": len(converter_mesh.faces),
            "edges": 0,
            "vertices": len(converter_mesh.vertices),
        }
        valid = True
        vertex_count, triangle_count = mesh_counts(converter_mesh)
        mesh = {
            "format": "indexed_triangles",
            "faces": [],
            "truncated": False,
            "vertex_count": vertex_count,
            "triangle_count": triangle_count,
        }
        units_source = "assumed"
    else:  # source_format_for_path currently guards this, retained for clarity
        raise AppError("UNSUPPORTED_FILE", f"Unsupported CAD format: {source_format}")

    size = cad_geometry.size_of(low, high)
    volume = _metric_volume_mm3(metrics)
    area = _metric_surface_area_mm2(metrics)
    bbox = _normalized_bbox(metrics, low, high, float(units["conversion_factor"]))
    low = bbox["min"]
    high = bbox["max"]
    size = bbox["size"]

    if units.get("warning"):
        import_warnings.append(
            {"code": "UNIT_ASSUMED", "message": units["warning"], "severity": "medium"}
        )
    if mesh.get("truncated"):
        import_warnings.append(
            {
                "code": "MESH_TRUNCATED",
                "message": "The mesh was truncated at the vertex/triangle cap.",
                "severity": "low",
            }
        )

    glb_url = f"/api/projects/{context.project.id}/model.glb"
    glb_metadata: dict[str, Any] | None = None
    try:
        cached = ensure_cached_glb(
            project_id=context.project.id,
            asset_id=authority.id,
            source_sha256=authority.sha256,
            source_path=path,
            source_format=source_format,
            options=ConversionOptions(
                mesh_deflection_mm=deflection,
                mesh_angle_rad=angle,
                max_triangles=150_000,
                compress=True,
            ),
            shape=shape,
            mesh=converter_mesh,
            units=units,
        )
        glb_metadata = cached.metadata
    except Exception as exc:
        # GLB delivery is additive: a conversion failure must not discard BREP
        # measurements, feature recognition, or a drawing-only quote.
        logger.warning("GLB conversion failed for asset %s: %s", authority.id, exc)
        import_warnings.append(
            {
                "code": "GLB_CONVERSION_FAILED",
                "message": "The 3D preview could not be generated; geometry analysis is still available.",
                "severity": "medium",
                "reason": str(exc)[:500],
            }
        )

    return {
        "asset_id": authority.id,
        "source_format": source_format,
        "units": units["normalized"],
        "units_source": units_source if not units.get("warning") else "assumed",
        "units_declaration": units,
        "bbox": {"min": low, "max": high, "size": size},
        "geometry": metrics,
        "glb_url": glb_url,
        "glb": glb_metadata,
        "volume_mm3": round(volume, 2),
        "surface_area_mm2": round(area, 2),
        "body_count": counts["solids"],
        "topology": counts,
        "is_valid": valid,
        "import_warnings": import_warnings,
        "features": features,
        "mesh": mesh,
        "min_confidence": min_confidence,
    }


def _brep_metrics(shape: Any, units: dict[str, Any]) -> dict[str, Any]:
    """Extract normalized geometry metadata from an OCCT B-rep."""

    try:
        from app.geometry.metrics import extract_shape_metrics
    except ImportError:
        return metrics_from_brep(shape, units["conversion_factor"])
    try:
        metrics = extract_shape_metrics(
            shape, source_type="brep", conversion_factor=units["conversion_factor"]
        )
    except Exception as exc:
        logger.warning("Shared B-rep geometry metrics failed; using the local fallback: %s", exc)
        return metrics_from_brep(shape, units["conversion_factor"])
    return metrics if isinstance(metrics, dict) else {}


def _mesh_metrics(mesh: Any, units: dict[str, Any]) -> dict[str, Any]:
    """Extract normalized geometry metadata from an STL mesh."""

    try:
        from app.geometry.metrics import extract_mesh_metrics
    except ImportError:
        return metrics_from_mesh(mesh, units["conversion_factor"])
    try:
        metrics = extract_mesh_metrics(
            mesh.vertices,
            mesh.faces,
            source_type="mesh",
            conversion_factor=units["conversion_factor"],
        )
    except Exception as exc:
        logger.warning("Shared mesh geometry metrics failed; using the local fallback: %s", exc)
        return metrics_from_mesh(mesh, units["conversion_factor"])
    return metrics if isinstance(metrics, dict) else {}


def _assumed_stl_units() -> dict[str, Any]:
    return {
        "source": "unknown",
        "normalized": "mm",
        "conversion_factor": 1.0,
        "confidence": 0.25,
        "ambiguous": False,
        "warning": "STL does not declare units; millimetres assumed.",
        "source_type": "stl",
    }


def _metric_volume_mm3(metrics: dict[str, Any]) -> float:
    value = metrics.get("volume_mm3")
    if value is None and metrics.get("volume_cm3") is not None:
        value = float(metrics["volume_cm3"]) * 1000.0
    return float(value or 0.0)


def _metric_surface_area_mm2(metrics: dict[str, Any]) -> float:
    value = metrics.get("surface_area_mm2")
    if value is None and metrics.get("surface_area_cm2") is not None:
        value = float(metrics["surface_area_cm2"]) * 100.0
    return float(value or 0.0)


def _normalized_bbox(
    metrics: dict[str, Any],
    fallback_low: dict[str, float] | None,
    fallback_high: dict[str, float] | None,
    fallback_factor: float,
) -> dict[str, dict[str, float]]:
    """Return a millimetre bbox, preferring the shared geometry contract."""

    low = (
        {key: float(value) * fallback_factor for key, value in fallback_low.items()}
        if fallback_low
        else None
    )
    high = (
        {key: float(value) * fallback_factor for key, value in fallback_high.items()}
        if fallback_high
        else None
    )
    size = (
        {key: high[key] - low[key] for key in ("x", "y", "z")}
        if low is not None and high is not None
        else None
    )

    bbox_mm = metrics.get("bbox_mm")
    if isinstance(bbox_mm, dict):
        parsed_min = _metric_vector(bbox_mm.get("min"))
        parsed_max = _metric_vector(bbox_mm.get("max"))
        parsed_size = _metric_vector(bbox_mm.get("size"))
        if parsed_min is not None and parsed_max is not None:
            low, high = parsed_min, parsed_max
        elif parsed_size is not None and low is not None:
            size = parsed_size
            high = {key: low[key] + size[key] for key in ("x", "y", "z")}
    elif isinstance(bbox_mm, (list, tuple)) and len(bbox_mm) == 6:
        parsed_min = _metric_vector(bbox_mm[:3])
        parsed_max = _metric_vector(bbox_mm[3:])
        if parsed_min is not None and parsed_max is not None:
            low, high = parsed_min, parsed_max

    explicit_min = _metric_vector(metrics.get("bbox_min_mm"))
    explicit_max = _metric_vector(metrics.get("bbox_max_mm"))
    if explicit_min is not None and explicit_max is not None:
        low, high = explicit_min, explicit_max

    if low is None or high is None:
        return {"min": low or {}, "max": high or {}, "size": size or {}}
    size = {key: high[key] - low[key] for key in ("x", "y", "z")}
    return {"min": low, "max": high, "size": size}


def _metric_vector(value: Any) -> dict[str, float] | None:
    if isinstance(value, dict):
        if all(key in value for key in ("x", "y", "z")):
            return {key: float(value[key]) for key in ("x", "y", "z")}
        return None
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return {"x": float(value[0]), "y": float(value[1]), "z": float(value[2])}
    return None


def _persist_cad_doc(
    session: Session, run: Run, authority: Asset | None, result: dict[str, Any] | None
) -> dict[str, Any] | None:
    if authority is None or result is None:
        return None
    session.merge(
        CadDoc(
            id=_new_id(),
            run_id=run.id,
            asset_id=authority.id,
            units=str(result.get("units", "mm")),
            units_source=str(result.get("units_source", "step_header")),
            data=result,
        )
    )
    return result


def _estimate_stage(
    session: Session,
    context: RunContext,
    run: Run,
    drawing_doc,
    cad_model,
    fusion_data,
):
    from app.domain.settings_store import get_settings_model

    settings = get_settings_model(session)
    drawing_model = (
        DrawingDocModel(**drawing_doc.model_dump(mode="json")) if drawing_doc is not None else None
    )

    bbox = None
    if cad_model is not None and cad_model.bbox is not None:
        bbox = cad_model.bbox.size.model_dump()
    elif drawing_model is not None:
        envelope = _drawing_envelope(drawing_model)
        if envelope:
            bbox = envelope

    basis = (
        EstimateBasis.CAD_PLUS_DRAWING
        if cad_model is not None and drawing_model is not None
        else (EstimateBasis.CAD if cad_model is not None else EstimateBasis.DRAWING)
    )

    plan = manufacturing_module.plan(
        cad_model.features if cad_model else [],
        cad_model,
        min_confidence=settings.advanced.min_feature_confidence,
        basis="cad" if cad_model else "drawing",
    )
    if cad_model is None and drawing_model is not None:
        plan = _synthetic_plan_from_drawing(drawing_model, settings.advanced.min_feature_confidence)

    estimate = pricing_estimator.estimate(
        basis=str(basis),
        bbox_size_mm=bbox,
        material=settings.material,
        pricing=settings.pricing,
        plan=plan,
        quantity=int(run.option("quantity", 1)),
    )
    material_price_present = bool(settings.material.price_per_kg)

    confidence_doc = confidence_module.compute_confidence(
        drawing=drawing_model,
        cad=cad_model,
        comparison=fusion_data,
        pricing_ready=True,
        material_price_present=material_price_present,
        has_estimate=True,
    )

    from app.core.ids import canonical_hash, new_id

    config_hash = canonical_hash(
        {
            "pricing": settings.pricing.model_dump(mode="json"),
            "material": settings.material.model_dump(mode="json"),
            "advanced": settings.advanced.model_dump(mode="json"),
            "basis": str(basis),
            "quantity": int(run.option("quantity", 1)),
        }
    )
    payload = {
        "basis": str(basis),
        "quantity": int(run.option("quantity", 1)),
        "currency": settings.pricing.currency,
        "lines": [line.model_dump(mode="json") for line in estimate["lines"]],
        "totals": estimate["totals"].model_dump(mode="json"),
        "stock": estimate["stock"],
        "itemized": estimate.get("itemized", []),
        "per_unit": estimate.get("per_unit", {}),
        "batch": estimate.get("batch", {}),
        "action_items": estimate.get("action_items", []),
        "plan": plan,
        "warnings": [w.model_dump(mode="json") for w in estimate["warnings"]],
        "confidence_score": confidence_doc.score,
        "confidence_factors": [f.model_dump(mode="json") for f in confidence_doc.factors],
        "confidence_penalties": [p.model_dump(mode="json") for p in confidence_doc.penalties],
        "config_hash": config_hash,
    }
    row = Estimate(
        id=new_id(),
        project_id=run.project_id,
        run_id=run.id,
        basis=str(basis),
        config_hash=config_hash,
        currency=settings.pricing.currency,
        total=estimate["totals"].total,
        confidence=confidence_doc.score / 100.0,
        data=payload,
    )
    session.add(row)
    session.flush()
    context.emit(
        "estimate",
        total=estimate["totals"].total,
        currency=settings.pricing.currency,
        confidence=confidence_doc.score,
        basis=str(basis),
    )
    return payload, confidence_doc


def _cad_doc_to_model(cad_doc: dict[str, Any]) -> CadDocModel:
    return CadDocModel(
        asset_id=cad_doc.get("asset_id", ""),
        units=str(cad_doc.get("units", "mm")),
        units_source=str(cad_doc.get("units_source", "step_header")),
        bbox=cad_doc.get("bbox"),
        volume_mm3=cad_doc.get("volume_mm3"),
        surface_area_mm2=cad_doc.get("surface_area_mm2"),
        body_count=int(cad_doc.get("body_count", 1) or 1),
        is_valid=bool(cad_doc.get("is_valid", True)),
        import_warnings=cad_doc.get("import_warnings", []),
        features=cad_doc.get("features", []),
        mesh=None,
        geometry=cad_doc.get("geometry"),
        glb_url=cad_doc.get("glb_url"),
    )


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
    size = {
        "x": top[0],
        "y": top[1] if len(top) > 1 else top[0],
        "z": top[2] if len(top) > 2 else top[0],
    }
    return size


def _synthetic_plan_from_drawing(drawing: DrawingDocModel, min_confidence: float) -> dict[str, Any]:
    """Drawing-only runs synthesize operations from extracted dimensions."""

    synthetic: list[dict[str, Any]] = []
    index = 0
    for page in drawing.pages:
        for dimension in page.dimensions:
            if dimension.value is None or dimension.confidence < min_confidence:
                continue
            kind = dimension.kind
            op_type = {
                "diameter": "drilling",
                "thread": "tapping",
                "chamfer": "chamfering",
                "slot": "slot_milling",
                "pocket": "pocket_milling",
            }.get(kind, "profile_milling")
            minutes = {
                "drilling": 1.5,
                "tapping": 3.0,
                "chamfering": 1.5,
                "slot_milling": 5.0,
                "pocket_milling": 8.0,
                "profile_milling": 4.0,
            }[op_type]
            index += 1
            synthetic.append(
                {
                    "operation_id": f"OP-D{index:03d}",
                    "type": op_type,
                    "feature_ids": [dimension.id],
                    "setup_id": "S-Z",
                    "orientation": {"x": 0, "y": 0, "z": 1},
                    "estimated_minutes": round(
                        minutes
                        * max(
                            0.5, min(3.0, (dimension.value_mm or dimension.value or 10.0) / 10.0)
                        ),
                        2,
                    ),
                    "tool": "end_mill" if op_type != "drilling" else "drill",
                    "confidence": dimension.confidence * 0.8,
                    "status": "confirmed" if dimension.confidence * 0.8 >= 0.75 else "candidate",
                    "auto_costed": dimension.confidence * 0.8 >= 0.75,
                    "basis": "drawing_only",
                }
            )
    setups = [
        {
            "setup_id": "S-Z",
            "orientation": {"x": 0, "y": 0, "z": 1},
            "feature_ids": [op["feature_ids"][0] for op in synthetic],
            "description": "Drawing-derived setup",
        }
    ]
    costed = [op for op in synthetic if op["auto_costed"]]
    return {
        "machine": "generic_3axis",
        "machine_axis_count": 3,
        "setups": setups,
        "operations": synthetic,
        "excluded_operations": [],
        "low_confidence_feature_ids": [],
        "total_cutting_time_min": round(sum(op["estimated_minutes"] for op in costed), 2),
        "total_setup_time_min": round(len(setups) * 30.0, 2),
        "total_tool_change_time_min": round(len({op["tool"] for op in costed}) * 0.25, 2),
        "total_inspection_time_min": round(len(costed) * 2.0, 2),
        "total_estimated_time_min": 0.0,
    }


def _fail(session: Session, run_id: str, exc: Exception) -> None:
    """Record a run failure (or cancellation) without masking the original."""

    run = session.get(Run, run_id)
    if run is None:
        return
    session.rollback()
    run = session.get(Run, run_id)
    if run is None:
        return
    if isinstance(exc, RunCancelled) or run.cancel_requested:
        run.status = RunStatus.CANCELLED
        run.error_code = "RUN_CANCELLED"
        run.error_message = "The run was cancelled."
    else:
        run.status = RunStatus.FAILED
        run.error_code = getattr(exc, "code", None) or "INTERNAL"
        run.error_message = getattr(exc, "message", None) or str(exc)[:500]
    run.finished_at = utcnow()
    run.stage = RunStage.DONE
    project = session.get(Project, run.project_id)
    if project is not None:
        project.status = "failed" if run.status == RunStatus.FAILED else "partial"
    try:
        session.add(
            RunEventRow(
                run_id=run.id,
                ts=iso(utcnow()) or "",
                level="ERROR",
                type="done",
                payload={
                    "status": str(run.status),
                    "code": run.error_code,
                    "message": run.error_message,
                },
            )
        )
        session.commit()
    except Exception:  # pragma: no cover - DB might be unusable
        session.rollback()
