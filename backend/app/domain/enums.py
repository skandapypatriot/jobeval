"""Enumerations shared across the domain, API, and pipelines."""

from __future__ import annotations

from enum import StrEnum


class AssetKind(StrEnum):
    CAD_STEP = "cad_step"
    CAD_STL = "cad_stl"
    DRAWING_PDF = "drawing_pdf"
    DRAWING_DXF = "drawing_dxf"
    ARCHIVE = "archive"
    OTHER = "other"


class AssetStatus(StrEnum):
    STORED = "stored"
    VALIDATED = "validated"
    REJECTED = "rejected"


class AssetRole(StrEnum):
    AUTHORITY = "authority"  # the CAD model, when present
    ENVELOPE = "envelope"  # the drawing
    REFERENCE = "reference"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @classmethod
    def terminal(cls) -> set[RunStatus]:
        return {cls.COMPLETED, cls.PARTIAL, cls.FAILED, cls.CANCELLED}


class RunStage(StrEnum):
    QUEUED = "queued"
    INGESTING = "ingesting"
    DRAWING = "drawing"
    CAD = "cad"
    FUSION = "fusion"
    ESTIMATE = "estimate"
    DONE = "done"


class ProjectStatus(StrEnum):
    IDLE = "idle"
    PROCESSING = "processing"
    READY = "ready"
    PARTIAL = "partial"
    FAILED = "failed"


class VlmPolicy(StrEnum):
    AUTO = "auto"
    ALWAYS = "always"
    RASTER_ONLY = "raster_only"
    OFF = "off"


class PageClassification(StrEnum):
    DRAWING = "drawing"
    SCANNED = "scanned"
    TEXT_DENSE = "text_dense"
    BLANK = "blank"


class PageStatus(StrEnum):
    OK = "ok"
    PARTIAL = "partial"
    FAILED = "failed"


class VlmStatus(StrEnum):
    OK = "ok"
    SKIPPED = "skipped"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"
    INVALID_JSON = "invalid_json"
    CACHED = "cached"


class Unit(StrEnum):
    MM = "mm"
    INCH = "inch"
    CM = "cm"
    M = "m"
    UNKNOWN = "unknown"

    @classmethod
    def factor_to_mm(cls, unit: Unit | str) -> float | None:
        try:
            key = Unit(unit)
        except ValueError:
            return None
        return {"mm": 1.0, "cm": 10.0, "m": 1000.0, "inch": 25.4}.get(key)


class UnitSource(StrEnum):
    DRAWING = "drawing"
    VLM = "vlm"
    ASSUMED = "assumed"
    USER = "user"


class DimensionKind(StrEnum):
    DIAMETER = "diameter"
    RADIUS = "radius"
    LINEAR = "linear"
    DEPTH = "depth"
    THREAD = "thread"
    CHAMFER = "chamfer"
    ANGLE = "angle"
    SLOT = "slot"
    POCKET = "pocket"
    OTHER = "other"


class EstimateBasis(StrEnum):
    CAD = "cad"
    DRAWING = "drawing"
    CAD_PLUS_DRAWING = "cad+drawing"


class FeatureType(StrEnum):
    THROUGH_HOLE = "through_hole"
    BLIND_HOLE = "blind_hole"
    COUNTERBORE = "counterbore"
    COUNTERSINK = "countersink"
    TAPPED_HOLE = "tapped_hole"
    REAMED_HOLE = "reamed_hole"
    CYLINDRICAL_BORE = "cylindrical_bore"
    RECTANGULAR_POCKET = "rectangular_pocket"
    CIRCULAR_POCKET = "circular_pocket"
    COMPLEX_POCKET = "complex_pocket"
    OPEN_SLOT = "open_slot"
    CLOSED_SLOT = "closed_slot"
    STEP = "step"
    CHAMFER = "chamfer"
    FILLET = "fillet"
    OTHER = "other"
