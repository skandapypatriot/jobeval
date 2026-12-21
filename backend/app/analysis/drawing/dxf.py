"""DXF extraction (secondary format).

Produces the same ``DrawingDocModel`` shape as the PDF pipeline with a single
page and no rendered image (``image_url=null``); the UI shows tables instead
of a canvas. Units come from ``$INSUNITS`` — never silently assumed.
"""

from __future__ import annotations

import contextlib
import logging
import math
import tempfile
from pathlib import Path

import ezdxf
from ezdxf.entities import DXFEntity

from app.analysis.drawing.normalize import to_mm
from app.domain.schemas import (
    Dimension,
    DrawingDocModel,
    Note,
    PageDoc,
    TextSpan,
    Warn,
)

_TEMP_DIR = Path(tempfile.gettempdir()) / "jobeval_dxf"
_TEMP_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger(__name__)

PARSER_VERSION = "dxf-1.0.0"
BLOCK_DEPTH_CAP = 5

_INSUNITS_MAP = {
    0: None,  # unitless -> unknown
    1: "inch",
    2: "ft",
    4: "mm",
    5: "cm",
    6: "m",
}


class DxfInvalid(Exception):
    pass


def parse_dxf(data: bytes, asset_id: str) -> DrawingDocModel:
    """Extract a DrawingDoc from DXF bytes."""

    temp_path = _TEMP_DIR / f"{asset_id}.dxf"
    try:
        temp_path.write_bytes(data)
        document = ezdxf.readfile(str(temp_path))
    except Exception as exc:
        raise DxfInvalid(f"The DXF file could not be read: {exc}") from exc
    finally:
        with contextlib.suppress(OSError):
            temp_path.unlink()

    warnings: list[Warn] = []
    header_units_raw = document.header.get("$INSUNITS", 0)
    units, units_source = _resolve_units(document, header_units_raw, warnings)

    dimensions: list[Dimension] = []
    notes: list[Note] = []
    spans: list[TextSpan] = []
    unsupported: set[str] = set()

    for entity in _iter_entities(document.modelspace(), depth=0, unsupported=unsupported):
        text = _entity_text(entity)
        bbox = _entity_bbox(entity)
        if entity.dxftype() in {"TEXT", "MTEXT", "ATTRIB", "ATTDEF"}:
            if text:
                spans.append(TextSpan(text=text, bbox=bbox))
                note = _note_from_text(text, len(notes) + 1, bbox)
                if note is not None:
                    notes.append(note)
        elif entity.dxftype() == "DIMENSION":
            try:
                measurement = entity.get_measurement()
            except Exception:
                measurement = None
            if measurement and math.isfinite(measurement):
                value_mm = to_mm(measurement, units) if units != "mm" else measurement
                dimensions.append(
                    Dimension(
                        id=f"D-1-{len(dimensions) + 1:04d}",
                        kind=_dimension_kind(entity),
                        value=round(measurement, 4),
                        unit=units,
                        unit_source="drawing" if units_source == "drawing" else "assumed",
                        value_mm=round(value_mm, 4) if value_mm is not None else None,
                        bbox=bbox,
                        sources=["text"],
                        confidence=0.8,
                    )
                )
    if unsupported:
        warnings.append(
            Warn(
                code="BLOCK_UNSUPPORTED",
                message=(
                    f"{len(unsupported)} unsupported entity type(s) were skipped: "
                    + ", ".join(sorted(unsupported)[:8])
                ),
                severity="low",
            )
        )
    if units_source == "assumed":
        warnings.append(
            Warn(
                code="UNIT_UNKNOWN",
                message="$INSUNITS is 0 (unitless); units were not assumed silently.",
                severity="high",
            )
        )

    page = PageDoc(
        page_no=1,
        classification="drawing",
        status="ok" if (dimensions or notes or spans) else "partial",
        confidence=0.7 if dimensions else 0.4,
        sources=["text"],
        vlm_status="skipped",
        dimensions=dimensions,
        notes=notes,
        text_spans=spans,
    )
    doc = DrawingDocModel(
        asset_id=asset_id,
        parser_version=PARSER_VERSION,
        source={"format": "dxf", "page_count": 1},
        units=units,
        units_source=units_source,
        units_confidence=0.9 if units_source == "drawing" else 0.2,
        pages=[page],
    )
    if dimensions:
        doc.confidence = page.confidence
    return doc


def _resolve_units(document, header_value: int, warnings: list[Warn]) -> tuple[str, str]:
    mapped = _INSUNITS_MAP.get(int(header_value or 0))
    if mapped in {"inch", "mm"}:
        return mapped, "drawing"
    if mapped is None:
        return "unknown", "assumed"
    warnings.append(
        Warn(
            code="UNIT_UNSUPPORTED",
            message=f"DXF declares units '{mapped}'; treated as millimetres for pricing.",
            severity="medium",
        )
    )
    return "mm", "drawing"


def _iter_entities(space, depth: int, unsupported: set[str]):
    for entity in space:
        dxftype = entity.dxftype()
        if dxftype == "INSERT":
            if depth >= BLOCK_DEPTH_CAP:
                unsupported.add("INSERT>5")
                continue
            try:
                virtual_entities = entity.virtual_entities()
            except Exception:
                unsupported.add("INSERT")
                continue
            yield from _iter_entities(virtual_entities, depth + 1, unsupported)
        elif dxftype in {"TEXT", "MTEXT", "ATTRIB", "ATTDEF", "DIMENSION", "LEADER", "MLEADER"}:
            yield entity
        elif dxftype in {"LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE", "SPLINE", "ELLIPSE"}:
            continue  # geometry only; not extracted in v1
        else:
            unsupported.add(dxftype)


def _entity_text(entity: DXFEntity) -> str | None:
    dxftype = entity.dxftype()
    try:
        if dxftype == "TEXT":
            return str(entity.dxf.text or "").strip()
        if dxftype == "MTEXT":
            return str(entity.plain_text() or "").strip()
        if dxftype in {"ATTRIB", "ATTDEF"}:
            return str(entity.dxf.text or "").strip()
        if dxftype in {"LEADER", "MLEADER"}:
            return None  # requires ezdxf.render; text kept minimal in v1
    except Exception:
        return None
    return None


def _dimension_kind(entity: DXFEntity) -> str:
    try:
        dimtype = int(entity.dxf.dimtype) & 7
    except Exception:
        return "linear"
    return {0: "linear", 1: "linear", 2: "angle", 3: "diameter", 4: "radius"}.get(
        dimtype, "linear"
    )


def _entity_bbox(entity: DXFEntity) -> tuple[float, float, float, float] | None:
    try:
        if hasattr(entity, "dxf") and all(
            hasattr(entity.dxf, name) for name in ("insert",)
        ):
            pass
        bbox = entity.bbox() if hasattr(entity, "bbox") else None
        if bbox is None:
            return None
        return (
            round(bbox.extmin.x, 4),
            round(bbox.extmin.y, 4),
            round(bbox.extmax.x, 4),
            round(bbox.extmax.y, 4),
        )
    except Exception:
        return None


def _note_from_text(text: str, index: int, bbox) -> Note | None:
    lowered = text.lower()
    category = "general"
    if "material" in lowered:
        category = "material"
    elif "finish" in lowered:
        category = "finish"
    elif "tol" in lowered:
        category = "gdt_or_tolerance"
    return Note(
        id=f"N-1-{index:04d}",
        category=category,
        text=text,
        bbox=bbox,
        sources=["text"],
        confidence=0.6,
    )
