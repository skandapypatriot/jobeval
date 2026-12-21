"""Merge text-derived and VLM annotations into one normalized page document.

Rules (§7.6):
- text-derived items come first, VLM items are matched onto them,
- a match requires value agreement within tolerance AND bbox IoU >= 0.25 or
  normalized raw_text equality,
- conflicting values are kept as separate items with a shared conflict group,
- title block merges field-by-field with VLM priority at confidence >= 0.7,
- every annotation keeps its ``sources`` list and confidence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.analysis.drawing.normalize import ExtractedValue
from app.analysis.drawing.schema import VlmPageResult
from app.domain.schemas import (
    Dimension,
    DrawingDocModel,
    GdtItem,
    GeneralTolerance,
    HoleCallout,
    MaterialSpec,
    Note,
    PageDoc,
    TextSpan,
    TitleBlockField,
    Tolerance,
    Warn,
)

VALUE_TOLERANCE_ABS = 0.01
VALUE_TOLERANCE_REL = 0.005
IOU_THRESHOLD = 0.25
VLM_TITLE_CONFIDENCE = 0.7
_MERGE_BOOST = 0.04


def iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    intersection = (ix1 - ix0) * (iy1 - iy0)
    area_a = max(0.0, (ax1 - ax0) * (ay1 - ay0))
    area_b = max(0.0, (bx1 - bx0) * (by1 - by0))
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def _norm_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"[\s⌀Ø°±]+", "", text).lower()


def _values_agree(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return False
    tolerance = max(VALUE_TOLERANCE_ABS, VALUE_TOLERANCE_REL * max(abs(a), abs(b)))
    return abs(a - b) <= tolerance


@dataclass
class PageInputs:
    page_no: int
    text_values: list[ExtractedValue]
    text_notes: list[ExtractedValue]  # keyword-style notes (material/finish/...)
    text_gdt: list[ExtractedValue]
    text_spans: list[tuple[str, tuple[float, float, float, float]]]
    vlm: VlmPageResult | None
    classification: str
    text_holes: list[dict] | None = None


def build_page_doc(inputs: PageInputs) -> PageDoc:
    """Produce the merged, normalized page document."""

    page = PageDoc(page_no=inputs.page_no)
    dimensions: list[Dimension] = []
    conflict_counter = 0

    # --- Dimensions -------------------------------------------------------
    used_vlm: set[int] = set()
    for index, text_value in enumerate(inputs.text_values):
        dimension = _dimension_from_text(text_value, inputs.page_no, index)
        match_index = _match_vlm_dimension(dimension, inputs.vlm, used_vlm)
        if match_index is not None:
            vlm_dim = inputs.vlm.dimensions[match_index]
            used_vlm.add(match_index)
            _merge_dimension(dimension, vlm_dim)
        dimensions.append(dimension)

    if inputs.vlm is not None:
        for index, vlm_dim in enumerate(inputs.vlm.dimensions):
            if index in used_vlm:
                continue
            duplicate = _find_existing_dimension(dimensions, vlm_dim)
            if duplicate is not None:
                _merge_dimension(duplicate, vlm_dim)
                continue
            if not _values_agree(duplicate.value if duplicate else None, vlm_dim.value):
                conflict = _find_conflicting(dimensions, vlm_dim)
                if conflict is not None:
                    conflict_counter += 1
                    group = f"C-{inputs.page_no}-{conflict_counter}"
                    conflict.conflict_group = group
                    dimensions.append(_dimension_from_vlm(vlm_dim, inputs.page_no, index, group))
                    continue
            dimensions.append(_dimension_from_vlm(vlm_dim, inputs.page_no, index))

    # --- GD&T ----------------------------------------------------------------
    gdt_items: list[GdtItem] = []
    used_gdt: set[int] = set()
    for index, text_value in enumerate(inputs.text_gdt):
        item = _gdt_from_text(text_value, inputs.page_no, index)
        if inputs.vlm is not None:
            for v_index, vlm_gdt in enumerate(inputs.vlm.gdt):
                if v_index in used_gdt:
                    continue
                same_kind = _norm_text(vlm_gdt.kind) == _norm_text(item.kind)
                box_overlap = (
                    item.bbox is not None
                    and vlm_gdt.bbox is not None
                    and iou(item.bbox, vlm_gdt.bbox) >= IOU_THRESHOLD
                )
                if same_kind and (
                    box_overlap or _values_agree(item.value, vlm_gdt.value)
                ):
                    item.sources = sorted(set(item.sources + ["vlm"]))
                    item.confidence = min(0.99, max(item.confidence, vlm_gdt.confidence) + 0.04)
                    if item.bbox is None and vlm_gdt.bbox is not None:
                        item.bbox = tuple(vlm_gdt.bbox)  # type: ignore[assignment]
                    if item.raw_text is None and vlm_gdt.raw_text:
                        item.raw_text = vlm_gdt.raw_text
                    used_gdt.add(v_index)
                    break
        gdt_items.append(item)
    if inputs.vlm is not None:
        for index, vlm_gdt in enumerate(inputs.vlm.gdt):
            if index in used_gdt:
                continue
            gdt_items.append(_gdt_from_vlm(vlm_gdt, inputs.page_no, index))

    # --- Grouped holes / countersinks ---------------------------------------
    hole_groups: list[HoleCallout] = []
    used_holes: set[int] = set()
    for index, text_hole in enumerate(inputs.text_holes or []):
        hole = _hole_from_text(text_hole, inputs.page_no, index)
        if inputs.vlm is not None:
            for v_index, vlm_hole in enumerate(inputs.vlm.hole_groups):
                if v_index in used_holes:
                    continue
                if _holes_agree(hole, vlm_hole):
                    used_holes.add(v_index)
                    _merge_hole(hole, vlm_hole)
                    break
        hole_groups.append(hole)
    if inputs.vlm is not None:
        for index, vlm_hole in enumerate(inputs.vlm.hole_groups):
            if index in used_holes:
                continue
            hole_groups.append(_hole_from_vlm(vlm_hole, inputs.page_no, index))

    # --- Notes -------------------------------------------------------------
    notes: list[Note] = []
    used_notes: set[int] = set()
    for index, text_note in enumerate(inputs.text_notes):
        note = _note_from_text(text_note, inputs.page_no, index)
        if inputs.vlm is not None:
            for v_index, vlm_note in enumerate(inputs.vlm.notes):
                if v_index in used_notes:
                    continue
                overlap = (
                    note.bbox is not None
                    and vlm_note.bbox is not None
                    and iou(note.bbox, vlm_note.bbox) >= IOU_THRESHOLD
                )
                same_text = _norm_text(note.text) and _norm_text(note.text) == _norm_text(vlm_note.text)
                if overlap or same_text:
                    note.sources = sorted(set(note.sources + ["vlm"]))
                    note.confidence = min(0.99, max(note.confidence, vlm_note.confidence) + 0.04)
                    used_notes.add(v_index)
                    break
        notes.append(note)
    if inputs.vlm is not None:
        for index, vlm_note in enumerate(inputs.vlm.notes):
            if index in used_notes:
                continue
            notes.append(_note_from_vlm(vlm_note, inputs.page_no, index))

    page.dimensions = dimensions
    page.hole_groups = hole_groups
    page.notes = notes
    page.gdt = gdt_items
    if inputs.vlm is not None:
        page.views = [
            {
                "name": view.name,
                "present": view.present,
                "required": view.required,
                "bbox": list(view.bbox) if view.bbox is not None else None,
                "confidence": view.confidence,
                "evidence": view.evidence,
                "source": "vlm",
            }
            for view in inputs.vlm.views
        ]
        page.missing_required_views = list(inputs.vlm.missing_required_views)
        for view in inputs.vlm.views:
            if view.required and not view.present:
                name = view.name.strip()
                if name and name not in page.missing_required_views:
                    page.missing_required_views.append(name)
    page.text_spans = [
        TextSpan(text=text, bbox=tuple(bbox) if bbox is not None else None)
        for text, bbox in inputs.text_spans
    ]
    page.sources = sorted(
        {
            source
            for item in dimensions + notes + gdt_items + hole_groups
            for source in item.sources
        }
    )
    page.vlm_status = _vlm_status(inputs.vlm)
    confidences = [item.confidence for item in dimensions + notes + gdt_items + hole_groups]
    if confidences:
        page.confidence = round(sum(confidences) / len(confidences), 4)
    return page


def build_document_warnings(doc: DrawingDocModel) -> list[Warn]:
    """Document-level warnings derived from page results (§7.6.8)."""

    warnings: list[Warn] = []
    for page in doc.pages:
        if page.vlm_status == "unavailable" and page.classification == "scanned":
            warnings.append(
                Warn(
                    code="VLM_UNAVAILABLE_ON_RASTER",
                    message=f"Page {page.page_no} is a scan but the vision model was unavailable.",
                    page=page.page_no,
                    severity="high",
                )
            )
        elif page.vlm_status in {"invalid_json", "failed"}:
            warnings.append(
                Warn(
                    code="PAGE_VLM_FAILED",
                    message=f"Page {page.page_no} vision extraction failed; text data only.",
                    page=page.page_no,
                    severity="medium",
                )
            )
        if page.confidence < 0.6 and (page.dimensions or page.notes or page.gdt):
            warnings.append(
                Warn(
                    code="LOW_PAGE_CONFIDENCE",
                    message=f"Page {page.page_no} extraction confidence is {page.confidence:.2f}.",
                    page=page.page_no,
                    severity="medium",
                )
            )
    conflict_pages = {
        dimension.conflict_group
        for page in doc.pages
        for dimension in page.dimensions
        if dimension.conflict_group
    }
    if conflict_pages:
        warnings.append(
            Warn(
                code="CONFLICTING_DIMENSION",
                message=(
                    f"{len(conflict_pages)} conflicting dimension value(s) found; "
                    "both readings are kept and need review."
                ),
                severity="medium",
            )
        )
    if doc.units_source == "assumed":
        warnings.append(
            Warn(
                code="UNIT_ASSUMED",
                message="No unit declaration was found; millimetres were assumed.",
                severity="medium",
            )
        )
    elif doc.units == "unknown":
        warnings.append(
            Warn(
                code="UNIT_UNKNOWN",
                message="The drawing does not declare units and none were detected.",
                severity="high",
            )
        )
    for conflict in doc.title_block_conflicts:
        warnings.append(conflict)
    if doc.qty_conflict:
        warnings.append(
            Warn(
                code="QUANTITY_CONFLICT",
                message=str(doc.qty_conflict.get("message", "Quantity sources conflict.")),
                action="review_quantity",
                severity="medium",
            )
        )
    missing_views = sorted(
        {
            view
            for page in doc.pages
            for view in page.missing_required_views
            if view
        }
    )
    if missing_views:
        warnings.append(
            Warn(
                code="MISSING_REQUIRED_VIEW",
                message=(
                    "Missing required drawing view(s): " + ", ".join(missing_views) + "."
                ),
                action="verify_drawing_views",
                severity="high",
            )
        )
    return warnings


def merge_title_block(
    doc: DrawingDocModel,
    vlm_title: dict[str, Any] | None,
    vlm_confidence: float,
    text_fields: dict[int, dict[str, tuple[str, float]]],
) -> None:
    """Field-by-field merge with VLM priority, per-field provenance, conflicts.

    ``text_fields`` maps page_no -> {field_name: (value, confidence)}.
    We aggregate every field seen on any page, then merge field-by-field:
    VLM (confidence >= 0.7) wins over text; first text entry wins otherwise.
    """

    merged: dict[str, TitleBlockField] = {}
    conflicts: list[Warn] = []
    vlm_title = vlm_title or {}

    text_agg: dict[str, tuple[str, float]] = {}
    for _page_no, fields in text_fields.items():
        for field_name, entry in fields.items():
            if field_name not in text_agg:
                text_agg[field_name] = entry

    all_keys = (set(text_agg.keys()) | set(vlm_title.keys())) - {"evidence"}
    title_evidence = vlm_title.get("evidence") or {}
    for key in sorted(all_keys):
        text_entry = text_agg.get(key)
        vlm_value = vlm_title.get(key)
        field_evidence = title_evidence.get(key) or {}
        field_confidence = float(
            field_evidence.get("confidence", vlm_confidence) or vlm_confidence
        )
        vlm_usable = (
            vlm_value is not None
            and str(vlm_value).strip() != ""
            and field_confidence >= VLM_TITLE_CONFIDENCE
        )
        if vlm_usable and text_entry and _norm_text(str(vlm_value)) != _norm_text(text_entry[0]):
            conflicts.append(
                Warn(
                    code="TITLE_BLOCK_CONFLICT",
                    message=(
                        f"Title block '{key}': vision read '{vlm_value}' but text extraction "
                        f"read '{text_entry[0]}'; the vision value was kept."
                    ),
                    severity="medium",
                )
            )
        if vlm_usable:
            merged[key] = TitleBlockField(
                value=str(vlm_value).strip(), source="vlm", confidence=field_confidence
            )
        elif text_entry:
            merged[key] = TitleBlockField(
                value=text_entry[0], source="text", confidence=text_entry[1]
            )
    doc.title_block = merged
    doc.title_block_conflicts = conflicts


def merge_material(doc: DrawingDocModel, vlm_material: dict | None, text_material: str | None) -> None:
    """VLM spec first, regex note second; never overwrite a user override."""

    if vlm_material and (vlm_material.get("name") or vlm_material.get("spec")):
        doc.material = MaterialSpec(
            name=vlm_material.get("name"),
            spec=vlm_material.get("spec"),
            standard=vlm_material.get("standard"),
            source="vlm",
            confidence=0.85,
        )
    elif text_material:
        doc.material = MaterialSpec(name=text_material, source="text", confidence=0.6)


def merge_general_tolerance(
    doc: DrawingDocModel, vlm_tolerance: dict | None
) -> None:
    if vlm_tolerance and (
        vlm_tolerance.get("linear") is not None
        or vlm_tolerance.get("angular") is not None
    ):
        doc.general_tolerance = GeneralTolerance(
            linear=vlm_tolerance.get("linear"),
            angular=vlm_tolerance.get("angular"),
            unit=vlm_tolerance.get("unit") or doc.units,
            source="vlm",
        )


# --- Constructors ---------------------------------------------------------------


def _dimension_from_text(value: ExtractedValue, page_no: int, index: int) -> Dimension:
    upper, lower = value.tolerance if value.tolerance else (None, None)
    return Dimension(
        id=f"D-{page_no}-{index + 1:04d}",
        kind=value.kind,
        value=value.value,
        unit="mm",
        unit_source="drawing",
        tolerance=Tolerance(upper=upper, lower=lower, unit="mm") if upper is not None else None,
        raw_text=value.raw_text,
        bbox=value.bbox,
        sources=["text"],
        confidence=value.confidence,
    )


def _dimension_from_vlm(
    vlm_dimension, page_no: int, index: int, conflict_group: str | None = None
) -> Dimension:
    tolerance = None
    if vlm_dimension.tolerance and (
        vlm_dimension.tolerance.upper is not None or vlm_dimension.tolerance.lower is not None
    ):
        tolerance = Tolerance(
            upper=vlm_dimension.tolerance.upper,
            lower=vlm_dimension.tolerance.lower,
            unit=vlm_dimension.unit,
        )
    return Dimension(
        id=f"D-{page_no}-{index + 1:04d}",
        kind=vlm_dimension.kind,
        value=vlm_dimension.value,
        unit=vlm_dimension.unit,
        unit_source="vlm",
        value_mm=None,
        tolerance=tolerance,
        raw_text=vlm_dimension.raw_text,
        bbox=tuple(vlm_dimension.bbox) if vlm_dimension.bbox else None,
        sources=["vlm"],
        confidence=vlm_dimension.confidence,
        conflict_group=conflict_group,
        axis=vlm_dimension.axis,
        is_datum=vlm_dimension.is_datum,
        quantity=vlm_dimension.quantity,
        through=vlm_dimension.through,
        depth=vlm_dimension.depth,
        countersink_major_diameter=vlm_dimension.countersink_major_diameter,
        countersink_angle=vlm_dimension.countersink_angle,
        evidence=dict(vlm_dimension.evidence),
    )


def _merge_dimension(dimension: Dimension, vlm_dimension) -> None:
    """Merge a VLM item into an existing text-derived dimension."""

    dimension.sources = sorted(set(dimension.sources + ["vlm"]))
    dimension.confidence = min(
        0.99, max(dimension.confidence, vlm_dimension.confidence) + _MERGE_BOOST
    )
    if dimension.bbox is None and vlm_dimension.bbox:
        dimension.bbox = tuple(vlm_dimension.bbox)  # type: ignore[assignment]
    if dimension.raw_text is None and vlm_dimension.raw_text:
        dimension.raw_text = vlm_dimension.raw_text
    if dimension.axis is None and vlm_dimension.axis is not None:
        dimension.axis = vlm_dimension.axis
    if not dimension.is_datum and vlm_dimension.is_datum:
        dimension.is_datum = True
    if dimension.quantity is None and vlm_dimension.quantity is not None:
        dimension.quantity = vlm_dimension.quantity
    if dimension.through is None and vlm_dimension.through is not None:
        dimension.through = vlm_dimension.through
    if dimension.depth is None and vlm_dimension.depth is not None:
        dimension.depth = vlm_dimension.depth
    if (
        dimension.countersink_major_diameter is None
        and vlm_dimension.countersink_major_diameter is not None
    ):
        dimension.countersink_major_diameter = vlm_dimension.countersink_major_diameter
    if dimension.countersink_angle is None and vlm_dimension.countersink_angle is not None:
        dimension.countersink_angle = vlm_dimension.countersink_angle
    if not dimension.evidence and vlm_dimension.evidence:
        dimension.evidence = dict(vlm_dimension.evidence)
    if dimension.tolerance is None and vlm_dimension.tolerance and (
        vlm_dimension.tolerance.upper is not None
        or vlm_dimension.tolerance.lower is not None
    ):
        dimension.tolerance = Tolerance(
            upper=vlm_dimension.tolerance.upper,
            lower=vlm_dimension.tolerance.lower,
            unit=dimension.unit,
        )


def _find_existing_dimension(dimensions: list[Dimension], vlm_dimension) -> Dimension | None:
    for dimension in dimensions:
        if dimension.kind != vlm_dimension.kind:
            continue
        if not _values_agree(dimension.value, vlm_dimension.value):
            continue
        if vlm_dimension.bbox and dimension.bbox:
            if iou(dimension.bbox, vlm_dimension.bbox) >= IOU_THRESHOLD:
                return dimension
        elif _norm_text(dimension.raw_text) == _norm_text(vlm_dimension.raw_text):
            return dimension
    return None


def _find_conflicting(dimensions: list[Dimension], vlm_dimension) -> Dimension | None:
    """Same kind, same-ish bbox, but disagreeing value -> a real conflict."""

    for dimension in dimensions:
        if dimension.kind != vlm_dimension.kind or dimension.conflict_group:
            continue
        if (
            dimension.bbox
            and vlm_dimension.bbox
            and iou(dimension.bbox, vlm_dimension.bbox) >= IOU_THRESHOLD
        ):
            return dimension
    return None


def _match_vlm_dimension(
    dimension: Dimension, vlm: VlmPageResult | None, used: set[int]
) -> int | None:
    if vlm is None:
        return None
    for index, vlm_dimension in enumerate(vlm.dimensions):
        if index in used or vlm_dimension.kind != dimension.kind:
            continue
        if not _values_agree(dimension.value, vlm_dimension.value):
            continue
        if dimension.bbox and vlm_dimension.bbox:
            if iou(dimension.bbox, vlm_dimension.bbox) >= IOU_THRESHOLD:
                return index
        elif _norm_text(dimension.raw_text) == _norm_text(vlm_dimension.raw_text):
            return index
    return None


def _hole_from_text(value: dict[str, Any], page_no: int, index: int) -> HoleCallout:
    bbox = value.get("bbox")
    return HoleCallout(
        id=f"H-{page_no}-{index + 1:04d}",
        quantity=value.get("quantity"),
        diameter=value.get("diameter"),
        diameter_unit=value.get("diameter_unit", "unknown"),
        through=value.get("through"),
        depth=value.get("depth"),
        depth_unit=value.get("depth_unit", "unknown"),
        countersink_major_diameter=value.get("countersink_major_diameter"),
        countersink_major_diameter_unit=value.get(
            "countersink_major_diameter_unit", "unknown"
        ),
        countersink_angle=value.get("countersink_angle"),
        raw_text=value.get("raw_text"),
        bbox=tuple(bbox) if bbox is not None else None,
        sources=["text"],
        confidence=float(value.get("confidence", 0.75)),
        evidence=dict(value.get("evidence") or {}),
    )


def _hole_from_vlm(value, page_no: int, index: int) -> HoleCallout:
    bbox = value.bbox
    return HoleCallout(
        id=f"H-{page_no}-{index + 1:04d}",
        quantity=value.quantity,
        diameter=value.diameter,
        diameter_unit=value.diameter_unit,
        through=value.through,
        depth=value.depth,
        depth_unit=value.depth_unit,
        countersink_major_diameter=value.countersink_major_diameter,
        countersink_major_diameter_unit=value.countersink_major_diameter_unit,
        countersink_angle=value.countersink_angle,
        raw_text=value.raw_text,
        bbox=tuple(bbox) if bbox is not None else None,
        sources=["vlm"],
        confidence=value.confidence,
        evidence=dict(value.evidence),
    )


def _holes_agree(hole: HoleCallout, vlm_hole) -> bool:
    if hole.quantity != vlm_hole.quantity:
        return False
    if hole.diameter is not None and vlm_hole.diameter is not None:
        return _values_agree(hole.diameter, vlm_hole.diameter)
    return _norm_text(hole.raw_text) == _norm_text(vlm_hole.raw_text)


def _merge_hole(hole: HoleCallout, vlm_hole) -> None:
    hole.sources = sorted(set(hole.sources + ["vlm"]))
    hole.confidence = min(0.99, max(hole.confidence, vlm_hole.confidence) + 0.04)
    if hole.bbox is None and vlm_hole.bbox is not None:
        hole.bbox = tuple(vlm_hole.bbox)
    if hole.raw_text is None and vlm_hole.raw_text:
        hole.raw_text = vlm_hole.raw_text
    if hole.through is None and vlm_hole.through is not None:
        hole.through = vlm_hole.through
    if hole.depth is None and vlm_hole.depth is not None:
        hole.depth = vlm_hole.depth
    if (
        hole.countersink_major_diameter is None
        and vlm_hole.countersink_major_diameter is not None
    ):
        hole.countersink_major_diameter = vlm_hole.countersink_major_diameter
    if hole.countersink_angle is None and vlm_hole.countersink_angle is not None:
        hole.countersink_angle = vlm_hole.countersink_angle
    if not hole.evidence and vlm_hole.evidence:
        hole.evidence = dict(vlm_hole.evidence)


def _gdt_from_text(value: ExtractedValue, page_no: int, index: int) -> GdtItem:
    return GdtItem(
        id=f"G-{page_no}-{index + 1:04d}",
        kind=value.kind,
        value=value.value,
        unit="mm",
        bbox=value.bbox,
        raw_text=value.raw_text,
        sources=["text"],
        confidence=value.confidence,
    )


def _gdt_from_vlm(vlm_gdt, page_no: int, index: int) -> GdtItem:
    return GdtItem(
        id=f"G-{page_no}-{index + 1:04d}",
        kind=vlm_gdt.kind,
        value=vlm_gdt.value,
        unit=vlm_gdt.unit,
        datums=list(vlm_gdt.datums),
        bbox=tuple(vlm_gdt.bbox) if vlm_gdt.bbox else None,
        raw_text=vlm_gdt.raw_text,
        sources=["vlm"],
        confidence=vlm_gdt.confidence,
    )


def _note_from_text(value: ExtractedValue, page_no: int, index: int) -> Note:
    category = _note_category(value.kind, value.raw_text)
    return Note(
        id=f"N-{page_no}-{index + 1:04d}",
        category=category,
        text=value.raw_text,
        bbox=value.bbox,
        sources=["text"],
        confidence=value.confidence,
    )


def _note_from_vlm(vlm_note, page_no: int, index: int) -> Note:
    return Note(
        id=f"N-{page_no}-{index + 1:04d}",
        category=vlm_note.category or "general",
        text=vlm_note.text,
        bbox=tuple(vlm_note.bbox) if vlm_note.bbox else None,
        sources=["vlm"],
        confidence=vlm_note.confidence,
    )


def _note_category(kind: str, text: str) -> str:
    lowered = (text or "").lower()
    if "material" in lowered or kind == "material":
        return "material"
    if "finish" in lowered or kind == "finish":
        return "finish"
    if "tolerance" in lowered or "tol" in lowered:
        return "gdt_or_tolerance"
    return "general"


def _vlm_status(vlm: VlmPageResult | None) -> str:
    if vlm is None:
        return "skipped"
    return "ok"
