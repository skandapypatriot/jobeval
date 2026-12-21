"""Deterministic text/regex extraction, unit handling, and value conversion.

The regex extractor is a fallback and cross-check for the VLM, never the
primary source. It requires a dimension *cue* (symbol, keyword, tolerance, or
unit) so that dates, sheet numbers, and revision strings never match.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.analysis.drawing.text_layer import TextLayer
from app.domain.enums import Unit

# --- Regexes ------------------------------------------------------------------

_NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"
_GROUPED_HOLE = re.compile(
    rf"(?P<quantity>\d+)\s*(?:X|×|x)\s*"
    rf"(?P<diameter>(?:[Ø⌀⏀]\s*{_NUMBER})|(?:DIA\.?\s*{_NUMBER}))",
    re.IGNORECASE,
)
_GROUPED_HOLE_DEPTH = re.compile(
    rf"(?:DEPTH|DEP|↧)\s*({_NUMBER})", re.IGNORECASE
)
_GROUPED_HOLE_THROUGH = re.compile(r"\bTHRU(?:GH)?\b", re.IGNORECASE)
_GROUPED_HOLE_COUNTERSINK = re.compile(r"(?:⌵|COUNTER\s*SINK|CSK)", re.IGNORECASE)
_GROUPED_HOLE_COUNTERSINK_SIZE = re.compile(
    rf"(?:[Ø⌀⏀]\s*)?({_NUMBER})\s*(?:X|×)\s*({_NUMBER})\s*°",
    re.IGNORECASE,
)
_GROUPED_HOLE_COUNTERSINK_SIZE_NO_X = re.compile(
    rf"(?:[Ø⌀⏀]\s*)?({_NUMBER})\s*({_NUMBER})\s*°", re.IGNORECASE
)
_FILENAME_QUANTITY = re.compile(
    r"(?<![A-Z0-9])(?:QNT|QTY|QUANTITY)\s*[-_=:#]?\s*(\d{1,6})(?![A-Z0-9])",
    re.IGNORECASE,
)
_BOM_QUANTITY = re.compile(
    r"(?<![A-Z0-9])(?:QTY|Q'TY|QUANTITY)\s*[:#=]?\s*(\d{1,6})(?![A-Z0-9])",
    re.IGNORECASE,
)
_SYMBOL_DIAMETER = re.compile(
    rf"(?:⌀|Ø|⏀|DIA\.?|DIAMETER)\s*({_NUMBER})", re.IGNORECASE
)
_RADIUS = re.compile(rf"(?<![A-Z])R\s*({_NUMBER})", re.IGNORECASE)
_THREAD = re.compile(
    rf"(?:M|UNC|UNF|NPT)\s*({_NUMBER})(?:\s*[x×]\s*({_NUMBER}))?", re.IGNORECASE
)
_DEPTH = re.compile(rf"(?:DEPTH|DP|↧|THRU\s+{_NUMBER})\s*({_NUMBER})?", re.IGNORECASE)
_CHAMFER = re.compile(rf"(?:CHAMFER|CHM)\s*({_NUMBER})", re.IGNORECASE)
_ANGLE = re.compile(rf"({_NUMBER})\s*(?:°|DEG)", re.IGNORECASE)
_TOLERANCE = re.compile(rf"±\s*({_NUMBER})")
_PLUS_MINUS = re.compile(
    rf"(?:\+\s*({_NUMBER})\s*/?\s*-\s*({_NUMBER})|({_NUMBER})\s+({_NUMBER}))?"
)
_INCH_MARK = re.compile(rf'({_NUMBER})\s*"')
_UNIT_DECLARATIONS = [
    (re.compile(r"ALL\s+DIMENSIONS?\s+(?:ARE\s+)?IN\s+INCH", re.IGNORECASE), "inch"),
    (re.compile(r"DIMENSIONS?\s+(?:ARE\s+)?IN\s+INCH", re.IGNORECASE), "inch"),
    (re.compile(r"ALL\s+DIMENSIONS?\s+(?:ARE\s+)?IN\s+MM", re.IGNORECASE), "mm"),
    (re.compile(r"DIMENSIONS?\s+(?:ARE\s+)?IN\s+M\.?M\.?", re.IGNORECASE), "mm"),
    (re.compile(r"UNITS?\s*[:=]?\s*INCH", re.IGNORECASE), "inch"),
    (re.compile(r"UNITS?\s*[:=]?\s*M\.?M\.?", re.IGNORECASE), "mm"),
    (re.compile(r"\bINCH(?:ES)?\b", re.IGNORECASE), "inch"),
    (re.compile(r"(?<![A-Z])MM(?![A-Z])", re.IGNORECASE), "mm"),
]
_TITLE_PATTERNS = {
    "part_number": re.compile(
        r"(?:PART\s*(?:NO\.?|NUMBER)|P/N|PART#)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-_/\.]{1,40})",
        re.IGNORECASE,
    ),
    "revision": re.compile(r"(?:REV(?:ISION)?\.?)\s*[:#]?\s*([A-Z0-9]{1,4})\b", re.IGNORECASE),
    "material": re.compile(
        r"(?:MATERIAL|MATERIAL SPEC|MAT'L)\s*[:#]?\s*([A-Z0-9][A-Z0-9 \-\+/\.]{1,60})",
        re.IGNORECASE,
    ),
    "finish": re.compile(r"(?:FINISH|SURFACE TREATMENT)\s*[:#]?\s*([A-Z0-9][A-Z0-9 \-\+/\.]{1,60})", re.IGNORECASE),
    "scale": re.compile(r"SCALE\s*[:#]?\s*(\d+\s*:\s*\d+)", re.IGNORECASE),
    "sheet": re.compile(r"SHEET\s*[:#]?\s*(\d+\s*(?:OF|/)\s*\d+|\d+)", re.IGNORECASE),
    "tolerance": re.compile(
        r"(?:GENERAL\s+TOL(?:ERANCE)?|TOL(?:ERANCE)?)\s*[:#]?\s*"
        r"([A-Z0-9±\.\- ]{1,40})",
        re.IGNORECASE,
    ),
    "title": re.compile(
        r"(?:DRAWING\s+TITLE|PART\s+TITLE|TITLE)\s*[:#]?\s*(.{1,80})",
        re.IGNORECASE,
    ),
    "company": re.compile(
        r"(?:COMPANY|ORGANIZATION|ORGANISATION|DRAWN\s+BY)\s*[:#]?\s*(.{1,80})",
        re.IGNORECASE,
    ),
}

_GDT_KEYWORDS = {
    "flatness": re.compile(r"FLATNESS|⌭", re.IGNORECASE),
    "straightness": re.compile(r"STRAIGHTNESS|—", re.IGNORECASE),
    "circularity": re.compile(r"CIRCULARITY|○", re.IGNORECASE),
    "cylindricity": re.compile(r"CYLINDRICITY|⌭", re.IGNORECASE),
    "parallelism": re.compile(r"PARALLEL(?:ISM)?|∥", re.IGNORECASE),
    "perpendicularity": re.compile(r"PERPENDICULAR(?:ITY)?|⊥", re.IGNORECASE),
    "angularity": re.compile(r"ANGULARITY|∠", re.IGNORECASE),
    "position": re.compile(r"POSITION|⌖|Ⓧ", re.IGNORECASE),
    "concentricity": re.compile(r"CONCENTRIC(?:ITY)?|◎", re.IGNORECASE),
    "profile": re.compile(r"PROFILE|⌒", re.IGNORECASE),
}

_DATE_LIKE = re.compile(r"\b\d{1,4}[-/.]\d{1,4}[-/.]\d{2,4}\b")
_REV_LIKE = re.compile(r"\bREV(?:ision)?\b", re.IGNORECASE)


@dataclass
class ExtractedValue:
    kind: str
    value: float | None
    raw_text: str
    bbox: tuple[float, float, float, float]
    tolerance: tuple[float, float] | None = None
    confidence: float = 0.6


def detect_unit_from_texts(texts: list[str]) -> tuple[str, float]:
    """Return ``(unit, confidence)`` from explicit declarations in the text.

    Only explicit declarations count; the caller decides what to do when
    nothing is found (assume mm with ``units_source="assumed"``).
    """

    scores: dict[str, float] = {}
    for text in texts:
        for pattern, unit in _UNIT_DECLARATIONS:
            if pattern.search(text):
                weight = 0.9 if "UNITS" in pattern.pattern or "DIMENSIONS" in pattern.pattern else 0.6
                scores[unit] = max(scores.get(unit, 0.0), weight)
    if not scores:
        return "unknown", 0.0
    unit = max(scores, key=lambda key: scores[key])
    return unit, scores[unit]


def extract_values(layer: TextLayer, unit: str) -> list[ExtractedValue]:
    """Extract candidate dimensions from merged text spans."""

    results: list[ExtractedValue] = []
    seen: set[tuple[str, float]] = set()
    for span in layer.spans:
        text = span.text
        if not text or span.bbox is None:
            continue
        if _DATE_LIKE.search(text) and not _SYMBOL_DIAMETER.search(text):
            continue
        for match in _SYMBOL_DIAMETER.finditer(text):
            value = _to_float(match.group(1))
            if value is None:
                continue
            tolerance = _find_tolerance(text, match.end())
            key = ("diameter", value)
            if key not in seen:
                seen.add(key)
                results.append(
                    ExtractedValue(
                        "diameter", value, text.strip(), span.bbox, tolerance, 0.75
                    )
                )
        for match in _RADIUS.finditer(text):
            if _REV_LIKE.match(text, match.start() - 1):
                continue
            value = _to_float(match.group(1))
            if value is None:
                continue
            key = ("radius", value)
            if key not in seen:
                seen.add(key)
                results.append(
                    ExtractedValue("radius", value, text.strip(), span.bbox, None, 0.7)
                )
        for match in _THREAD.finditer(text):
            value = _to_float(match.group(1))
            if value is None:
                continue
            key = ("thread", value)
            if key not in seen:
                seen.add(key)
                results.append(
                    ExtractedValue("thread", value, text.strip(), span.bbox, None, 0.7)
                )
        for match in _DEPTH.finditer(text):
            value = _to_float(match.group(1))
            if value is None:
                continue
            key = ("depth", value)
            if key not in seen:
                seen.add(key)
                results.append(
                    ExtractedValue("depth", value, text.strip(), span.bbox, None, 0.65)
                )
        for match in _CHAMFER.finditer(text):
            value = _to_float(match.group(1))
            if value is None:
                continue
            key = ("chamfer", value)
            if key not in seen:
                seen.add(key)
                results.append(
                    ExtractedValue("chamfer", value, text.strip(), span.bbox, None, 0.65)
                )
        for match in _ANGLE.finditer(text):
            value = _to_float(match.group(1))
            if value is None:
                continue
            key = ("angle", value)
            if key not in seen:
                seen.add(key)
                results.append(
                    ExtractedValue("angle", value, text.strip(), span.bbox, None, 0.6)
                )
    return results


def parse_grouped_hole_callout(
    text: str,
    *,
    bbox: tuple[float, float, float, float] | None = None,
    confidence: float = 0.9,
) -> dict[str, Any] | None:
    """Parse one quantity-grouped hole/countersink callout.

    The returned dictionary is deliberately evidence-first: every parsed value is
    accompanied by the complete raw callout and normalized bbox.  Unreadable
    optional values remain ``None`` rather than being inferred.
    """

    if not text:
        return None
    match = _GROUPED_HOLE.search(text)
    if match is None:
        return None

    diameter_match = re.search(_NUMBER, match.group("diameter"))
    diameter = _to_float(diameter_match.group(0)) if diameter_match else None
    quantity = int(match.group("quantity"))

    # Stop before a second grouped callout on the same text line.
    next_group = _GROUPED_HOLE.search(text, match.end())
    segment = text[match.start() : next_group.start() if next_group else len(text)]

    through_match = _GROUPED_HOLE_THROUGH.search(segment)
    depth_match = _GROUPED_HOLE_DEPTH.search(segment)
    countersink_match = _GROUPED_HOLE_COUNTERSINK.search(segment)

    countersink_major_diameter: float | None = None
    countersink_angle: float | None = None
    if countersink_match is not None:
        countersink_segment = segment[countersink_match.end() :]
        size_match = _GROUPED_HOLE_COUNTERSINK_SIZE.search(countersink_segment)
        if size_match is None:
            size_match = _GROUPED_HOLE_COUNTERSINK_SIZE_NO_X.search(countersink_segment)
        if size_match is not None:
            countersink_major_diameter = _to_float(size_match.group(1))
            countersink_angle = _to_float(size_match.group(2))

    evidence: dict[str, Any] = {
        "source": "text",
        "raw_text": text.strip(),
        "matched_text": segment.strip(),
        "bbox": list(bbox) if bbox is not None else None,
        "features": [],
    }
    if through_match is not None:
        evidence["features"].append("through")
    if depth_match is not None:
        evidence["features"].append("depth")
    if countersink_match is not None:
        evidence["features"].append("countersink")

    return {
        "quantity": quantity,
        "diameter": diameter,
        "diameter_unit": "unknown",
        "through": True if through_match is not None else None,
        "depth": _to_float(depth_match.group(1)) if depth_match else None,
        "depth_unit": "unknown",
        "countersink_major_diameter": countersink_major_diameter,
        "countersink_major_diameter_unit": "unknown",
        "countersink_angle": countersink_angle,
        "raw_text": text.strip(),
        "bbox": list(bbox) if bbox is not None else None,
        "confidence": max(0.0, min(1.0, confidence)),
        "evidence": evidence,
    }


def parse_grouped_hole_callouts(
    text: str,
    *,
    bbox: tuple[float, float, float, float] | None = None,
    confidence: float = 0.9,
) -> list[dict[str, Any]]:
    """Parse every grouped hole callout in one text span."""

    if not text:
        return []
    matches = list(_GROUPED_HOLE.finditer(text))
    results: list[dict[str, Any]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        segment = text[match.start() : end]
        parsed = parse_grouped_hole_callout(
            segment,
            bbox=bbox,
            confidence=confidence,
        )
        if parsed is not None:
            results.append(parsed)
    return results


def extract_grouped_holes(layer: TextLayer) -> list[dict[str, Any]]:
    """Extract grouped hole/countersink callouts from a page text layer."""

    results: list[dict[str, Any]] = []
    seen: set[tuple[int | None, float | None, str]] = set()
    for span in layer.spans:
        for callout in parse_grouped_hole_callouts(
            span.text,
            bbox=span.bbox,
            confidence=0.9,
        ):
            key = (
                callout.get("quantity"),
                callout.get("diameter"),
                str(callout.get("raw_text", "")),
            )
            if key in seen:
                continue
            seen.add(key)
            results.append(callout)
    return results


def parse_filename_quantity(filename: str | None) -> int | None:
    """Parse an explicit quantity tag such as ``Qnt4`` or ``QTY-4``."""

    if not filename:
        return None
    match = _FILENAME_QUANTITY.search(filename)
    if match is None:
        return None
    quantity = int(match.group(1))
    return quantity if quantity > 0 else None


def filename_quantity_evidence(filename: str | None) -> dict[str, Any] | None:
    """Return the filename quantity and its exact source evidence."""

    if not filename:
        return None
    match = _FILENAME_QUANTITY.search(filename)
    if match is None:
        return None
    quantity = int(match.group(1))
    if quantity <= 0:
        return None
    return {
        "source": "filename",
        "value": quantity,
        "raw_text": match.group(0),
        "filename": filename,
        "confidence": 0.95,
    }


def extract_bom_quantity(layer: TextLayer) -> tuple[int | None, dict[str, Any] | None]:
    """Extract a QTY/QUANTITY value from a BOM or title-block table."""

    for span in layer.spans:
        match = _BOM_QUANTITY.search(span.text)
        if match is None:
            continue
        quantity = int(match.group(1))
        if quantity <= 0:
            continue
        return quantity, {
            "source": "bom_title_block",
            "value": quantity,
            "raw_text": match.group(0),
            "page_no": layer.page_no,
            "bbox": list(span.bbox) if span.bbox is not None else None,
            "confidence": 0.8,
        }
    return None, None


def reconcile_quantities(
    filename_quantity: int | str | None,
    bom_quantity: int | None,
    *,
    filename_evidence: dict[str, Any] | None = None,
    bom_evidence: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Reconcile filename and BOM quantities without discarding either value.

    Deterministic rule: an explicit filename quantity tag identifies the requested
    batch/order quantity and therefore wins over a title-block ``QTY`` value, which
    commonly describes one item shown on a sheet.  Both values and their evidence
    remain in the conflict object.
    """

    if isinstance(filename_quantity, str):
        filename_quantity = parse_filename_quantity(filename_quantity)
    if filename_quantity is None or bom_quantity is None:
        return None
    if filename_quantity == bom_quantity:
        return None

    filename_source = filename_evidence or {
        "source": "filename",
        "value": filename_quantity,
        "raw_text": f"QTY{filename_quantity}",
        "confidence": 0.9,
    }
    bom_source = bom_evidence or {
        "source": "bom_title_block",
        "value": bom_quantity,
        "raw_text": f"QTY: {bom_quantity}",
        "confidence": 0.8,
    }
    confidence = min(
        float(filename_source.get("confidence", 0.9)),
        float(bom_source.get("confidence", 0.8)),
    )
    return {
        "filename_quantity": int(filename_quantity),
        "bom_quantity": int(bom_quantity),
        "selected_quantity": int(filename_quantity),
        "resolution": "filename_quantity_tag_preferred",
        "confidence": round(max(0.0, min(1.0, confidence)), 4),
        "message": (
            f"Filename quantity {filename_quantity} conflicts with BOM/title-block "
            f"quantity {bom_quantity}; selected {filename_quantity} because an explicit "
            "filename quantity tag denotes the requested batch/order quantity. Both "
            "values remain available for review."
        ),
        "sources": [
            {**filename_source, "value": int(filename_quantity)},
            {**bom_source, "value": int(bom_quantity)},
        ],
    }


def extract_ordinate_envelope(
    annotations: Sequence[Mapping[str, Any] | Any],
    *,
    unit: str = "unknown",
) -> dict[str, Any] | None:
    """Extract a baseline/ordinate envelope from explicitly axis-aware ordinates.

    Only dimensions marked as ``ordinate`` participate.  A printed zero datum is
    required; unrelated linear/overall dimensions are never substituted for it.
    ``max_coordinates`` contains the greatest coordinate on each axis, while
    ``overall_size`` contains the coordinate span from the minimum to maximum.
    """

    if hasattr(annotations, "dimensions"):
        annotations = annotations.dimensions  # type: ignore[assignment]

    ordinates: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    for annotation in annotations:
        kind = str(_annotation_field(annotation, "kind", "") or "").lower()
        evidence = _annotation_field(annotation, "evidence", {}) or {}
        is_ordinate = kind == "ordinate" or bool(
            _annotation_field(annotation, "is_ordinate", False)
        )
        if not is_ordinate:
            continue

        value = _annotation_field(annotation, "value", None)
        if value is None:
            value = _annotation_field(annotation, "coordinate", None)
        if value is None:
            value = _annotation_field(annotation, "ordinate_value", None)
        try:
            coordinate = float(value) if value is not None else None
        except (TypeError, ValueError):
            coordinate = None
        if coordinate is None:
            continue

        axis = _annotation_field(annotation, "axis", None)
        if axis is None:
            axis = _annotation_field(annotation, "ordinate_axis", None)
        if axis is None and isinstance(evidence, Mapping):
            axis = evidence.get("axis")
        normalized_axis = str(axis).lower() if axis is not None else None
        if normalized_axis not in {"x", "y", "z"}:
            normalized_axis = None

        item = {
            "value": coordinate,
            "axis": normalized_axis,
            "raw_text": _annotation_field(annotation, "raw_text", None),
            "bbox": _annotation_field(annotation, "bbox", None),
            "confidence": float(_annotation_field(annotation, "confidence", 0.5) or 0.5),
            "is_datum": bool(_annotation_field(annotation, "is_datum", False)),
            "evidence": evidence,
        }
        if normalized_axis is None:
            unresolved.append(item)
        else:
            ordinates.append(item)

    datums = [item for item in ordinates if abs(item["value"]) < 1e-12]
    if not datums:
        return None

    axes: dict[str, dict[str, Any]] = {}
    for axis in ("x", "y", "z"):
        values = [item for item in ordinates if item["axis"] == axis]
        if not values:
            continue
        coordinates = [float(item["value"]) for item in values]
        # The located zero is the common origin for every measured axis, even
        # when the printed datum edge is labelled with only one axis.
        origin_coordinates = [0.0, *coordinates]
        axis_confidence = sum(float(item["confidence"]) for item in values) / len(values)
        axes[axis] = {
            "max_coordinate": round(max(origin_coordinates), 6),
            "min_coordinate": round(min(origin_coordinates), 6),
            "extent": round(max(origin_coordinates) - min(origin_coordinates), 6),
            "ordinate_count": len(values),
            "confidence": round(max(0.0, min(1.0, axis_confidence)), 4),
        }

    max_coordinates = {
        axis: values["max_coordinate"] for axis, values in axes.items()
    }
    overall_size = {axis: values["extent"] for axis, values in axes.items()}
    datum = sorted(datums, key=lambda item: (not item["is_datum"], item["axis"] or ""))[0]
    confidences = [float(item["confidence"]) for item in ordinates]
    confidence = sum(confidences) / len(confidences) if confidences else 0.0
    result: dict[str, Any] = {
        "method": "ordinate_baseline",
        "unit": unit,
        "datum": {
            "value": 0.0,
            "axis": datum["axis"],
            "raw_text": datum["raw_text"],
            "bbox": datum["bbox"],
            "confidence": datum["confidence"],
            "evidence": datum["evidence"],
        },
        "datums": datums,
        "axes": axes,
        "max_coordinates": max_coordinates,
        "overall_size": overall_size,
        "confidence": round(max(0.0, min(1.0, confidence)), 4),
    }
    for axis, value in max_coordinates.items():
        result[axis] = value
    if unresolved:
        result["unresolved_ordinates"] = unresolved
    return result


def extract_title_fields(layer: TextLayer) -> dict[str, tuple[str, float]]:
    """Regex-extract title-block fields. Lower priority than VLM."""

    found: dict[str, tuple[str, float]] = {}
    for span in layer.spans:
        if span.bbox is None:
            continue
        for field_name, pattern in _TITLE_PATTERNS.items():
            if field_name in found:
                continue
            match = pattern.search(span.text)
            if match:
                value = match.group(1).strip()
                if value:
                    found[field_name] = (value, 0.6)
    return found


def extract_gdt(layer: TextLayer) -> list[ExtractedValue]:
    """Extract GD&T keywords with values from text spans."""

    results: list[ExtractedValue] = []
    for span in layer.spans:
        if span.bbox is None:
            continue
        for kind, pattern in _GDT_KEYWORDS.items():
            match = pattern.search(span.text)
            if not match:
                continue
            after = span.text[match.end() :]
            number = re.search(_NUMBER, after)
            value = _to_float(number.group(0)) if number else None
            if value is None:
                continue
            results.append(
                ExtractedValue(kind, value, span.text.strip(), span.bbox, None, 0.6)
            )
            break
    return results


def find_inch_marker(layer: TextLayer) -> bool:
    """True when a number is directly followed by a double-quote (inches)."""

    return any(span.text and _INCH_MARK.search(span.text) for span in layer.spans)


# --- Unit conversion ------------------------------------------------------------


def to_mm(value: float, unit: str) -> float | None:
    factor = Unit.factor_to_mm(unit)
    if factor is None:
        return None
    return value * factor


def convert_tolerance(
    tolerance: tuple[float, float] | None, unit: str
) -> tuple[float, float] | None:
    if tolerance is None:
        return None
    factor = Unit.factor_to_mm(unit)
    if factor is None:
        return tolerance
    return (tolerance[0] * factor, tolerance[1] * factor)


def _find_tolerance(text: str, start: int) -> tuple[float, float] | None:
    segment = text[start : start + 24]
    match = _TOLERANCE.search(segment)
    if match:
        value = _to_float(match.group(1))
        if value is not None:
            return (value, -value)
    return None


def _annotation_field(annotation: Mapping[str, Any] | Any, name: str, default: Any = None) -> Any:
    if isinstance(annotation, Mapping):
        return annotation.get(name, default)
    return getattr(annotation, name, default)


def _to_float(text: str | None) -> float | None:
    if text is None:
        return None
    try:
        return float(text)
    except ValueError:
        return None
