"""Strict Pydantic schema for VLM drawing extraction.

The generated JSON schema is sent to the model with the system prompt.  Values
are untrusted: malformed bboxes/confidences are normalized where possible and
unreadable values remain ``null`` instead of being guessed.
"""

from __future__ import annotations

import json
import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

UnitLiteral = Literal["mm", "inch", "cm", "m", "unknown"]
AxisLiteral = Literal["x", "y", "z"]
DimensionKindLiteral = Literal[
    "diameter",
    "radius",
    "linear",
    "ordinate",
    "overall",
    "depth",
    "thread",
    "chamfer",
    "angle",
    "slot",
    "pocket",
    "other",
]
GdtKindLiteral = Literal[
    "flatness",
    "straightness",
    "circularity",
    "cylindricity",
    "parallelism",
    "perpendicularity",
    "angularity",
    "position",
    "concentricity",
    "profile",
]
NoteCategoryLiteral = Literal["material", "finish", "gdt_or_tolerance", "general"]


def _clamp_bbox(value: list[float] | tuple[float, ...]) -> list[float]:
    x0, y0, x1, y1 = value
    values = [float(v) for v in (x0, y0, x1, y1)]
    if not all(math.isfinite(v) for v in values):
        return [0.0, 0.0, 0.0, 0.0]
    x0, x1 = sorted((values[0], values[2]))
    y0, y1 = sorted((values[1], values[3]))
    return [
        max(0.0, min(1.0, x0)),
        max(0.0, min(1.0, y0)),
        max(0.0, min(1.0, x1)),
        max(0.0, min(1.0, y1)),
    ]


def _clamp_confidence(value: float | None) -> float:
    if value is None or not math.isfinite(float(value)):
        return 0.0
    return max(0.0, min(1.0, float(value)))


class StrictVlmModel(BaseModel):
    """Base model used to generate a closed JSON schema."""

    model_config = ConfigDict(extra="forbid")


class VlmTolerance(StrictVlmModel):
    upper: float | None = None
    lower: float | None = None


class VlmDimension(StrictVlmModel):
    id: str | None = None
    kind: DimensionKindLiteral = "other"
    value: float | None = None
    unit: str = "unknown"
    tolerance: VlmTolerance | None = None
    raw_text: str | None = None
    bbox: list[float] | None = None
    feature_hint: str | None = None
    confidence: float = 0.5
    axis: AxisLiteral | None = None
    is_datum: bool = False
    quantity: int | None = None
    through: bool | None = None
    depth: float | None = None
    countersink_major_diameter: float | None = None
    countersink_angle: float | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return None
        if len(value) != 4 or any(not isinstance(v, (int, float)) for v in value):
            raise ValueError("bbox must be [x0,y0,x1,y1] numbers")
        return _clamp_bbox(value)

    @field_validator("confidence")
    @classmethod
    def _check_confidence(cls, value: float) -> float:
        return _clamp_confidence(value)

    @field_validator("unit")
    @classmethod
    def _check_unit(cls, value: str) -> str:
        allowed = {"mm", "inch", "cm", "m", "unknown", "in", '"'}
        normalized = value.strip().lower()
        if normalized in {"in", '"'}:
            return "inch"
        return normalized if normalized in allowed else "unknown"


class VlmHoleGroup(StrictVlmModel):
    """A quantity-grouped hole, optionally followed by a countersink."""

    id: str | None = None
    quantity: int | None = None
    diameter: float | None = None
    diameter_unit: str = "unknown"
    through: bool | None = None
    depth: float | None = None
    depth_unit: str = "unknown"
    countersink_major_diameter: float | None = None
    countersink_major_diameter_unit: str = "unknown"
    countersink_angle: float | None = None
    raw_text: str | None = None
    bbox: list[float] | None = None
    confidence: float = 0.5
    evidence: dict[str, Any] = Field(default_factory=dict)

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return None
        if len(value) != 4 or any(not isinstance(v, (int, float)) for v in value):
            raise ValueError("bbox must be [x0,y0,x1,y1] numbers")
        return _clamp_bbox(value)

    @field_validator("confidence")
    @classmethod
    def _check_confidence(cls, value: float) -> float:
        return _clamp_confidence(value)


class VlmNote(StrictVlmModel):
    id: str | None = None
    category: NoteCategoryLiteral = "general"
    text: str
    bbox: list[float] | None = None
    confidence: float = 0.5

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return None
        if len(value) != 4 or any(not isinstance(v, (int, float)) for v in value):
            raise ValueError("bbox must be [x0,y0,x1,y1] numbers")
        return _clamp_bbox(value)

    @field_validator("confidence")
    @classmethod
    def _check_confidence(cls, value: float) -> float:
        return _clamp_confidence(value)


class VlmGdt(StrictVlmModel):
    id: str | None = None
    kind: GdtKindLiteral = "position"
    value: float | None = None
    unit: str = "unknown"
    datums: list[str] = Field(default_factory=list)
    raw_text: str | None = None
    bbox: list[float] | None = None
    confidence: float = 0.5

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return None
        if len(value) != 4 or any(not isinstance(v, (int, float)) for v in value):
            raise ValueError("bbox must be [x0,y0,x1,y1] numbers")
        return _clamp_bbox(value)

    @field_validator("confidence")
    @classmethod
    def _check_confidence(cls, value: float) -> float:
        return _clamp_confidence(value)


class VlmTitleBlock(StrictVlmModel):
    part_number: str | None = None
    revision: str | None = None
    material: str | None = None
    finish: str | None = None
    title: str | None = None
    scale: str | None = None
    sheet: str | None = None
    company: str | None = None
    tolerance: str | None = None
    quantity: int | None = None
    evidence: dict[str, dict[str, Any]] = Field(default_factory=dict)


class VlmMaterialSpec(StrictVlmModel):
    name: str | None = None
    spec: str | None = None
    standard: str | None = None


class VlmGeneralTolerance(StrictVlmModel):
    linear: float | None = None
    angular: float | None = None
    unit: str | None = None


class VlmView(StrictVlmModel):
    name: str
    present: bool = True
    required: bool = False
    bbox: list[float] | None = None
    confidence: float = 0.5
    evidence: dict[str, Any] = Field(default_factory=dict)

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return None
        if len(value) != 4 or any(not isinstance(v, (int, float)) for v in value):
            raise ValueError("bbox must be [x0,y0,x1,y1] numbers")
        return _clamp_bbox(value)

    @field_validator("confidence")
    @classmethod
    def _check_confidence(cls, value: float) -> float:
        return _clamp_confidence(value)


class VlmPageResult(StrictVlmModel):
    """Validated shape of one VLM page extraction."""

    units_detected: UnitLiteral = "unknown"
    units_confidence: float = 0.0
    page_confidence: float | None = None
    title_block: VlmTitleBlock = Field(default_factory=VlmTitleBlock)
    material_specification: VlmMaterialSpec = Field(default_factory=VlmMaterialSpec)
    general_tolerance: VlmGeneralTolerance = Field(default_factory=VlmGeneralTolerance)
    dimensions: list[VlmDimension] = Field(default_factory=list)
    hole_groups: list[VlmHoleGroup] = Field(default_factory=list)
    notes: list[VlmNote] = Field(default_factory=list)
    gdt: list[VlmGdt] = Field(default_factory=list)
    views: list[VlmView] = Field(default_factory=list)
    missing_required_views: list[str] = Field(default_factory=list)
    bom_quantity: int | None = None
    bom_quantity_evidence: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)

    @field_validator("units_confidence", "page_confidence")
    @classmethod
    def _check_confidence(cls, value: float | None) -> float | None:
        return None if value is None else _clamp_confidence(value)

    @field_validator("dimensions", "hole_groups", "notes", "gdt", "views", mode="before")
    @classmethod
    def _empty_if_not_list(cls, value: object) -> object:
        return value if isinstance(value, list) else []

    @field_validator(
        "title_block",
        "material_specification",
        "general_tolerance",
        mode="before",
    )
    @classmethod
    def _empty_if_not_object(cls, value: object) -> object:
        return value if isinstance(value, dict) else {}

    def compute_page_confidence(self) -> float:
        if self.page_confidence is not None and 0.0 <= self.page_confidence <= 1.0:
            return self.page_confidence
        values = (
            [item.confidence for item in self.dimensions]
            + [item.confidence for item in self.hole_groups]
            + [item.confidence for item in self.notes]
            + [item.confidence for item in self.gdt]
            + [item.confidence for item in self.views]
        )
        if not values:
            return 0.0
        return sum(values) / len(values)


class VlmSchemaError(ValueError):
    """Raised when model output cannot be parsed into :class:`VlmPageResult`."""


def parse_vlm_json(raw: str | bytes) -> VlmPageResult:
    """Parse raw model text into the validated schema.

    Accepts JSON with optional markdown fencing and leading prose; raises
    :class:`VlmSchemaError` when no valid object can be recovered.
    """

    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    text = raw.strip()
    if not text:
        raise VlmSchemaError("Empty response")
    candidate = _strip_fences(text)
    try:
        return VlmPageResult.model_validate_json(candidate)
    except Exception:
        pass
    # Try the largest {...} block.
    for candidate in _object_candidates(text):
        try:
            return VlmPageResult.model_validate_json(candidate)
        except Exception:
            continue
    raise VlmSchemaError("No valid JSON object matching the schema was found")


def _strip_fences(text: str) -> str:
    if text.startswith("```"):
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1 :]
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def _object_candidates(text: str) -> list[str]:
    candidates = []
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])
    # Truncated JSON: attempt progressive repair by closing open brackets.
    if start != -1 and end < start:
        candidates.append(_close_truncated(text[start:]))
    return candidates


def _close_truncated(fragment: str) -> str:
    """Best-effort repair of a truncated JSON object."""

    cleaned = fragment.rstrip().rstrip(",")
    # Remove a trailing partial string literal.
    if cleaned.count('"') % 2 == 1:
        last_quote = cleaned.rfind('"')
        cleaned = cleaned[:last_quote].rstrip().rstrip(",:")
    stack: list[str] = []
    in_string = False
    escape = False
    for char in cleaned:
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "{[":
            stack.append(char)
        elif char in "}]" and stack:
            stack.pop()
    if in_string:
        cleaned = cleaned.rstrip().rstrip(",") + '"'
    for opener in reversed(stack):
        cleaned += "}" if opener == "{" else "]"
    return cleaned


def schema_json() -> str:
    """Compact JSON-schema string embedded in the prompt and repair calls."""

    return json.dumps(VlmPageResult.model_json_schema(), separators=(",", ":"))
