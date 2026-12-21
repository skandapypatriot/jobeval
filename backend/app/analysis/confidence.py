"""Explainable, calibrated confidence model (§10.3).

The weighted score remains auditable through explicit factors and penalties.
A 0.50 floor is applied to ordinary uncertainty (for example an assumed unit,
a missing optional title-block field, or a quantity conflict).  Only genuinely
illegible content, a missing required view, or failed extraction may produce a
component confidence below 0.50.
"""

from __future__ import annotations

import math
from typing import Any

from app.domain.schemas import (
    CadDocModel,
    ConfidenceDoc,
    ConfidenceFactor,
    ConfidencePenalty,
    DrawingDocModel,
)

WEIGHTS = {
    "geometry": (0.35, "CAD geometry"),
    "drawing": (0.30, "Drawing extraction"),
    "completeness": (0.20, "Data completeness"),
    "agreement": (0.15, "CAD/drawing agreement"),
}

PENALTY_POINTS = {
    "UNIT_ASSUMED": -5,
    "VLM_UNAVAILABLE_ON_RASTER": -10,
    "MATERIAL_PRICE_MISSING": -10,
    "NO_FEATURES": -5,
    "LOW_DRAWING_CONFIDENCE": -5,
    "CAD_INVALID": -20,
    "MESH_TRUNCATED": -3,
    "QUANTITY_CONFLICT": -3,
    "MISSING_REQUIRED_VIEW": -10,
    "EXTRACTION_FAILED": -15,
    "ILLEGIBLE_CONTENT": -15,
}
MAX_PENALTY = 40.0
CONFIDENCE_FLOOR = 0.50


def calibrate_component_confidence(
    raw_confidence: float,
    *,
    extraction_failed: bool = False,
    illegible: bool = False,
    missing_required_view: bool = False,
) -> float:
    """Calibrate a 0..1 extraction confidence without hiding ordinary caveats.

    Non-catastrophic uncertainty is floored at 0.50.  The three explicit severe
    flags are the only conditions under which a score below 0.50 is allowed.
    """

    try:
        value = float(raw_confidence)
    except (TypeError, ValueError):
        value = 0.0
    if not math.isfinite(value):
        value = 0.0
    value = max(0.0, min(1.0, value))
    severe = extraction_failed or illegible or missing_required_view
    if severe:
        return round(value, 4)
    return round(max(CONFIDENCE_FLOOR, value), 4)


def compute_confidence(
    *,
    drawing: DrawingDocModel | None,
    cad: CadDocModel | None,
    comparison: dict[str, Any] | None,
    pricing_ready: bool,
    material_price_present: bool,
    has_estimate: bool,
) -> ConfidenceDoc:
    factors: list[ConfidenceFactor] = []
    penalties: list[ConfidencePenalty] = []

    severe_reasons: list[str] = []

    # --- geometry ------------------------------------------------------------
    if cad is None:
        geometry_score = 0.0
    elif not cad.is_valid:
        geometry_score = 0.0
        severe_reasons.append("CAD geometry extraction failed validation")
    elif cad.units_source != "assumed":
        geometry_score = 1.0
    else:
        geometry_score = 0.75

    # --- drawing ----------------------------------------------------------------
    drawing_severe = _drawing_severe_reasons(drawing)
    severe_reasons.extend(drawing_severe)
    if drawing is not None:
        drawing_score = calibrate_component_confidence(
            drawing.confidence,
            extraction_failed="failed extraction" in drawing_severe,
            illegible="illegible content" in drawing_severe,
            missing_required_view="missing required view" in drawing_severe,
        )
    else:
        drawing_score = 0.0

    # --- completeness ---------------------------------------------------------
    present = 0
    total = 5
    if cad is not None and cad.bbox is not None:
        present += 1
    if drawing is not None and (drawing.material or drawing.title_block.get("material")):
        present += 1
    if drawing is not None and drawing.units != "unknown":
        present += 1
    if cad is not None and cad.features:
        present += 1
    if material_price_present and pricing_ready:
        present += 1
    completeness_score = present / total

    # --- agreement -------------------------------------------------------------
    if comparison is None or cad is None or drawing is None:
        agreement_score = 0.6
    else:
        summary = comparison.get("summary", {})
        matches = summary.get("matched", 0)
        high_severity = sum(
            1
            for check in comparison.get("checks", [])
            if check.get("status") == "mismatch" and check.get("severity") == "high"
        )
        agreement_score = 1.0 - min(1.0, high_severity / max(1, matches + high_severity))

    raw_scores = {
        "geometry": geometry_score,
        "drawing": drawing_score,
        "completeness": completeness_score,
        "agreement": agreement_score,
    }
    for key, (weight, label) in WEIGHTS.items():
        score = raw_scores[key]
        factors.append(
            ConfidenceFactor(
                key=key,
                label=label,
                weight=weight,
                score=round(score, 4),
                contribution=round(weight * score * 100, 2),
            )
        )

    # --- penalties ----------------------------------------------------------------
    total_penalty = 0.0

    def add_penalty(code: str, points: float, message: str) -> None:
        nonlocal total_penalty
        total_penalty += points
        penalties.append(ConfidencePenalty(code=code, points=points, message=message))

    if drawing is not None and drawing.units_source == "assumed":
        add_penalty(
            "UNIT_ASSUMED",
            PENALTY_POINTS["UNIT_ASSUMED"],
            "Drawing units were assumed (mm); this is reviewable but not catastrophic.",
        )
    if drawing is not None and any(
        page.vlm_status == "unavailable" and page.classification == "scanned"
        for page in drawing.pages
    ):
        add_penalty(
            "VLM_UNAVAILABLE_ON_RASTER",
            PENALTY_POINTS["VLM_UNAVAILABLE_ON_RASTER"],
            "A scanned page could not be analysed by the vision model.",
        )
    if not material_price_present:
        add_penalty(
            "MATERIAL_PRICE_MISSING",
            PENALTY_POINTS["MATERIAL_PRICE_MISSING"],
            "Material price is missing; the quote uses a documented catalog fallback rate.",
        )
    if (cad is None or not cad.features) and (
        drawing is None
        or not any(page.dimensions or page.hole_groups for page in drawing.pages)
    ):
        add_penalty(
            "NO_FEATURES",
            PENALTY_POINTS["NO_FEATURES"],
            "No machinable features were detected.",
        )
    if drawing is not None and drawing.confidence < 0.5:
        add_penalty(
            "LOW_DRAWING_CONFIDENCE",
            PENALTY_POINTS["LOW_DRAWING_CONFIDENCE"],
            f"Drawing extraction confidence is {drawing.confidence:.2f}.",
        )
    if cad is not None and not cad.is_valid:
        add_penalty(
            "CAD_INVALID",
            PENALTY_POINTS["CAD_INVALID"],
            "CAD geometry failed validation.",
        )
    if cad is not None and cad.mesh and cad.mesh.truncated:
        add_penalty(
            "MESH_TRUNCATED",
            PENALTY_POINTS["MESH_TRUNCATED"],
            "The 3D mesh was truncated at the size cap.",
        )
    if drawing is not None and drawing.qty_conflict:
        add_penalty(
            "QUANTITY_CONFLICT",
            PENALTY_POINTS["QUANTITY_CONFLICT"],
            "Filename and BOM quantities conflict; both values are retained for review.",
        )
    if "missing required view" in drawing_severe:
        add_penalty(
            "MISSING_REQUIRED_VIEW",
            PENALTY_POINTS["MISSING_REQUIRED_VIEW"],
            "At least one required engineering view is missing.",
        )
    if "failed extraction" in drawing_severe:
        add_penalty(
            "EXTRACTION_FAILED",
            PENALTY_POINTS["EXTRACTION_FAILED"],
            "Drawing extraction failed for all usable page content.",
        )
    if "illegible content" in drawing_severe:
        add_penalty(
            "ILLEGIBLE_CONTENT",
            PENALTY_POINTS["ILLEGIBLE_CONTENT"],
            "The extracted drawing text is genuinely illegible.",
        )
    if comparison:
        mismatch_high = [
            check
            for check in comparison.get("checks", [])
            if check.get("status") == "mismatch" and check.get("severity") == "high"
        ]
        if mismatch_high:
            points = max(-20.0, -5.0 * len(mismatch_high))
            add_penalty(
                "HIGH_SEVERITY_MISMATCH",
                points,
                f"{len(mismatch_high)} high-severity CAD/drawing mismatch(es).",
            )

    total_penalty = max(total_penalty, -MAX_PENALTY)
    weighted = sum(factor.weight * factor.score for factor in factors)
    raw_score = 100 * min(1.0, max(0.0, weighted + total_penalty / 100.0))
    floor_applied = not severe_reasons and raw_score < CONFIDENCE_FLOOR * 100
    score = int(round(max(CONFIDENCE_FLOOR * 100, raw_score) if not severe_reasons else raw_score))
    if score == 100 and (penalties or any(f.score < 1.0 for f in factors)):
        score = 99
    if floor_applied:
        factors.append(
            ConfidenceFactor(
                key="calibration_floor",
                label="Ordinary-uncertainty floor",
                weight=0.0,
                score=1.0,
                contribution=0.0,
            )
        )
    return ConfidenceDoc(score=score, factors=factors, penalties=penalties)


def _drawing_severe_reasons(drawing: DrawingDocModel | None) -> list[str]:
    if drawing is None:
        return []
    reasons: list[str] = []
    if drawing.missing_required_views:
        reasons.append("missing required view")
    warning_codes = {warning.code.upper() for warning in drawing.warnings}
    if (
        warning_codes & {"MISSING_REQUIRED_VIEW", "MISSING_VIEW"}
        and "missing required view" not in reasons
    ):
        reasons.append("missing required view")
    if warning_codes & {"EXTRACTION_FAILED"}:
        reasons.append("failed extraction")

    failed_pages = []
    illegible_pages = []
    for page in drawing.pages:
        structured = (
            page.dimensions
            + page.hole_groups
            + page.notes
            + page.gdt
            + page.views
        )
        if (
            page.classification != "blank"
            and page.vlm_status in {"invalid_json", "failed", "unavailable"}
            and not structured
        ):
            failed_pages.append(page.page_no)
        if structured and all(item.confidence < 0.5 for item in structured):
            illegible_pages.append(page.page_no)
    if failed_pages:
        reasons.append("failed extraction")
    if illegible_pages:
        reasons.append("illegible content")
    return list(dict.fromkeys(reasons))
