"""CAD <-> drawing fusion: association, discrepancies, read-only report (§9)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from app.domain.enums import DimensionKind
from app.domain.schemas import CadDocModel, Discrepancy, DrawingDocModel, Warn

ENVELOPE_TOLERANCE_MM = 0.5
ENVELOPE_TOLERANCE_REL = 0.005
HOLE_DIAMETER_TOLERANCE_MM = 0.05
DIMENSION_TOLERANCE_MM = 0.1

_KIND_TO_FEATURE_TYPES: dict[str, set[str]] = {
    "diameter": {"through_hole", "blind_hole", "counterbore", "countersink", "cylindrical_bore"},
    "radius": {"fillet"},
    "depth": {"through_hole", "blind_hole", "rectangular_pocket", "complex_pocket", "open_slot"},
    "thread": {"tapped_hole", "through_hole", "blind_hole"},
    "chamfer": {"chamfer", "countersink"},
    "linear": set(),  # envelope handled separately
    "angle": set(),
    "slot": {"open_slot", "closed_slot"},
    "pocket": {"rectangular_pocket", "circular_pocket", "complex_pocket"},
    "other": set(),
}


def _short_id(kind: str, index: int) -> str:
    digest = hashlib.sha1(f"{kind}|{index}".encode()).hexdigest()[:6].upper()
    return f"C-{digest}"


@dataclass
class FusionInputs:
    drawing: DrawingDocModel | None
    cad: CadDocModel | None


def fuse(inputs: FusionInputs) -> dict[str, Any]:
    """Compare CAD and drawing; never mutates either input."""

    checks: list[Discrepancy] = []
    warnings: list[Warn] = []
    drawing = inputs.drawing
    cad = inputs.cad

    if cad is None or drawing is None:
        summary = {
            "matched": 0,
            "mismatched": 0,
            "drawing_only": 0,
            "model_only": 0,
            "needs_review": 0,
        }
        return {
            "schema_version": 1,
            "checks": [],
            "summary": summary,
            "warnings": [w.model_dump(mode="json") for w in warnings],
        }

    drawing_dims = [
        (dimension, page.page_no)
        for page in drawing.pages
        for dimension in page.dimensions
        if dimension.value is not None
    ]

    # --- Envelope check -------------------------------------------------------
    cad_size = cad.bbox.size if cad.bbox else None
    envelope_dims = [
        (dim, page_no)
        for dim, page_no in drawing_dims
        if dim.kind == DimensionKind.LINEAR and dim.value_mm is not None
    ]
    matched_features: set[str] = set()
    if cad_size is not None and envelope_dims:
        cad_sizes = sorted(
            [cad_size.x, cad_size.y, cad_size.z], reverse=True
        )
        drawing_sizes = sorted(
            [dim.value_mm for dim, _ in envelope_dims], reverse=True
        )[:3]
        used: set[int] = set()
        envelope_checks = 0
        for cad_value in cad_sizes:
            if cad_value <= 0:
                continue
            best_index, best_delta = None, None
            for index, drawing_value in enumerate(drawing_sizes):
                if index in used:
                    continue
                delta = abs(cad_value - drawing_value)
                tolerance = max(ENVELOPE_TOLERANCE_MM, ENVELOPE_TOLERANCE_REL * max(cad_value, drawing_value))
                if best_delta is None or delta < best_delta:
                    best_index, best_delta = index, delta
            if best_index is not None and best_delta is not None:
                tolerance = max(
                    ENVELOPE_TOLERANCE_MM,
                    ENVELOPE_TOLERANCE_REL * max(cad_value, drawing_sizes[best_index]),
                )
                used.add(best_index)
                envelope_checks += 1
                status = "match" if best_delta <= tolerance else "mismatch"
                checks.append(
                    Discrepancy(
                        id=_short_id("envelope", len(checks)),
                        kind="envelope",
                        drawing={"value": drawing_sizes[best_index], "unit": "mm"},
                        model={"value": round(cad_value, 3), "unit": "mm"},
                        delta=round(best_delta, 3),
                        tolerance=round(tolerance, 3),
                        status=status,  # type: ignore[arg-type]
                        severity="high" if status == "mismatch" else "low",
                        message="Overall size comparison between CAD bbox and drawing dimension.",
                    )
                )
        if envelope_checks == 0:
            warnings.append(
                Warn(
                    code="FUSION_NO_ENVELOPE",
                    message="No drawing envelope dimension could be compared with the CAD bbox.",
                    severity="low",
                )
            )

    # --- Feature association ----------------------------------------------------
    for feature in cad.features:
        matched_features.add(feature.id)
        feature_types = _KIND_TO_FEATURE_TYPES.get("diameter", set())
        if feature.type in {"through_hole", "blind_hole", "counterbore", "countersink"}:
            candidates = [
                (dim, page_no)
                for dim, page_no in drawing_dims
                if dim.kind in {"diameter", "thread"} and dim.value_mm is not None
            ]
            diameter = feature.diameter_mm
            if diameter is None:
                continue
            matches = [
                (dim, page_no)
                for dim, page_no in candidates
                if abs(dim.value_mm - diameter)
                <= max(HOLE_DIAMETER_TOLERANCE_MM, 0.01 * diameter)
            ]
            if matches:
                dim, page_no = matches[0]
                status = "match"
                delta = round(abs(dim.value_mm - diameter), 4)
                tolerance = max(HOLE_DIAMETER_TOLERANCE_MM, 0.01 * diameter)
                checks.append(
                    Discrepancy(
                        id=_short_id("feature", len(checks)),
                        kind="feature_diameter",
                        feature_ref=feature.id,
                        drawing={"value": dim.value, "unit": dim.unit, "raw_text": dim.raw_text},
                        model={"value": round(diameter, 3), "unit": "mm"},
                        delta=delta,
                        tolerance=round(tolerance, 4),
                        status=status,  # type: ignore[arg-type]
                        severity="low",
                        message=f"Drawing page {page_no} dimension matches {feature.type} diameter.",
                    )
                )
            else:
                checks.append(
                    Discrepancy(
                        id=_short_id("feature", len(checks)),
                        kind="feature_diameter",
                        feature_ref=feature.id,
                        model={"value": round(diameter, 3), "unit": "mm"},
                        status="model_only",  # type: ignore[arg-type]
                        severity="medium",
                        message=f"No drawing dimension matches the {feature.type} ⌀{diameter:.2f} mm.",
                    )
                )

    # Drawing dimensions with no CAD counterpart of the same kind.
    cad_types = {feature.type for feature in cad.features}
    for dim, page_no in drawing_dims:
        if dim.kind in {"linear", "angle"}:
            continue
        expected_types = _KIND_TO_FEATURE_TYPES.get(dim.kind, set())
        if expected_types and expected_types & cad_types:
            continue
        if dim.kind == "diameter" and any(t in cad_types for t in ("through_hole", "blind_hole", "counterbore")):
            continue
        checks.append(
            Discrepancy(
                id=_short_id("drawing_only", len(checks)),
                kind="drawing_dimension",
                drawing={"value": dim.value, "unit": dim.unit, "raw_text": dim.raw_text},
                status="drawing_only",  # type: ignore[arg-type]
                severity="low",
                message=f"Drawing dimension (page {page_no}, {dim.kind}) has no CAD counterpart.",
            )
        )

    summary = {
        "matched": sum(1 for c in checks if c.status == "match"),
        "mismatched": sum(1 for c in checks if c.status == "mismatch"),
        "drawing_only": sum(1 for c in checks if c.status == "drawing_only"),
        "model_only": sum(1 for c in checks if c.status == "model_only"),
        "needs_review": sum(1 for c in checks if c.status == "needs_review"),
    }
    return {
        "schema_version": 1,
        "checks": [check.model_dump(mode="json") for check in checks],
        "summary": summary,
        "warnings": [w.model_dump(mode="json") for w in warnings],
    }
