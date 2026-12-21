"""Typed API contracts (Pydantic v2).

Requests use ``extra="forbid"`` so a stale client gets a loud 422. Responses
include ``schema_version`` at the top level. Stored audit blobs (page
``vlm_json``) may keep extra keys; API responses here do not.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SchemaVersion = Annotated[int, Field(ge=1, le=1)]
NonNegativeFloat = Annotated[float, Field(ge=0)]
BBox4 = tuple[float, float, float, float]


class StrictModel(BaseModel):
    """Base for request models: unknown keys are rejected."""

    model_config = ConfigDict(extra="forbid")


class Warn(BaseModel):
    """A warning with a stable code and an optional suggested action."""

    model_config = ConfigDict(extra="allow")

    code: str
    message: str
    action: str | None = None
    page: int | None = None
    asset_id: str | None = None
    severity: Literal["low", "medium", "high"] | None = None


# --- §5.1 Error envelope ------------------------------------------------------


class ErrorBody(BaseModel):
    code: str
    message: str
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody


# --- §5.2 Intake --------------------------------------------------------------


class IntakeAsset(BaseModel):
    id: str
    kind: str
    original_name: str
    size_bytes: int
    sha256: str
    status: str = "stored"
    role: str | None = None


class IntakeIgnored(BaseModel):
    name: str
    reason: str


class IntakeResponse(BaseModel):
    schema_version: SchemaVersion = 1
    project_id: str
    run_id: str
    assets: list[IntakeAsset]
    ignored: list[IntakeIgnored] = Field(default_factory=list)
    stream: str


# --- §5.3 Workspace aggregate --------------------------------------------------


class ProjectSummary(BaseModel):
    id: str
    name: str
    status: str
    created_at: str | None = None


class AssetSummary(BaseModel):
    id: str
    kind: str
    original_name: str
    size_bytes: int
    sha256: str


class RunState(BaseModel):
    id: str
    status: str
    stage: str
    progress: float = 0.0
    started_at: str | None = None
    finished_at: str | None = None
    message: str | None = None
    error: ErrorBody | None = None
    basis: str | None = None


class PageSummary(BaseModel):
    page_no: int
    width_pt: float
    height_pt: float
    status: str
    classification: str | None = None
    image_url: str | None = None
    confidence: float = 0.0
    counts: dict[str, int] = Field(default_factory=dict)


class TitleBlockSummary(BaseModel):
    part_number: str | None = None
    revision: str | None = None
    material: str | None = None
    finish: str | None = None
    scale: str | None = None
    sheet: str | None = None
    title: str | None = None
    company: str | None = None
    tolerance: str | None = None
    quantity: int | None = None


class DrawingSummaryCounts(BaseModel):
    dimensions: int = 0
    notes: int = 0
    gdt: int = 0
    holes: int = 0


class DrawingSlice(BaseModel):
    asset_id: str | None = None
    page_count: int = 0
    units: str = "unknown"
    units_source: str = "assumed"
    confidence: float = 0.0
    parser_version: str | None = None
    summary: DrawingSummaryCounts = Field(default_factory=DrawingSummaryCounts)
    materials: list[str] = Field(default_factory=list)
    title_block: TitleBlockSummary = Field(default_factory=TitleBlockSummary)
    filename_quantity: int | None = None
    bom_quantity: int | None = None
    qty_conflict: dict[str, Any] | None = None
    envelope: dict[str, Any] | None = None
    pages: list[PageSummary] = Field(default_factory=list)
    warnings: list[Warn] = Field(default_factory=list)
    error: ErrorBody | None = None


class FeatureSummary(BaseModel):
    id: str
    type: str
    confidence: float = 0.0
    diameter_mm: float | None = None
    depth_mm: float | None = None
    quantity: int = 1
    axis: dict[str, float] | None = None
    location: dict[str, float] | None = None
    review_state: str = "raw"


class CadSlice(BaseModel):
    asset_id: str | None = None
    units: str = "mm"
    units_source: str = "step_header"
    bbox: dict[str, Any] | None = None
    geometry: dict[str, Any] | None = None
    volume_mm3: float | None = None
    surface_area_mm2: float | None = None
    is_valid: bool = True
    feature_count: int = 0
    mesh_url: str | None = None
    glb_url: str | None = None
    mesh_truncated: bool = False
    features: list[FeatureSummary] = Field(default_factory=list)
    warnings: list[Warn] = Field(default_factory=list)
    error: ErrorBody | None = None


class Discrepancy(BaseModel):
    id: str
    kind: str
    feature_ref: str | None = None
    drawing: dict[str, Any] | None = None
    model: dict[str, Any] | None = None
    delta: float | None = None
    tolerance: float | None = None
    status: Literal["match", "mismatch", "drawing_only", "model_only", "needs_review"]
    severity: Literal["low", "medium", "high"] = "low"
    message: str | None = None
    review_state: str = "raw"
    review_note: str | None = None


class ComparisonSlice(BaseModel):
    matched: int = 0
    mismatched: int = 0
    drawing_only: int = 0
    model_only: int = 0
    needs_review: int = 0
    discrepancies: list[Discrepancy] = Field(default_factory=list)
    warnings: list[Warn] = Field(default_factory=list)


class EstimateLine(BaseModel):
    id: str
    group: str = "other"
    label: str
    quantity: float = 1.0
    unit: str = "currency"
    rate: float | None = None
    subtotal: float | None = None
    checked: bool = True
    editable: bool = False
    formula: str | None = None
    provenance: str | None = None


class EstimateTotals(BaseModel):
    base: float = 0.0
    overhead: float = 0.0
    margin: float = 0.0
    contingency: float = 0.0
    tax: float = 0.0
    total: float = 0.0


class EstimateSlice(BaseModel):
    id: str | None = None
    basis: str | None = None
    currency: str = "INR"
    quantity: int = 1
    total: float | None = None
    subtotal: float | None = None
    confidence: float = 0.0
    lines: list[EstimateLine] = Field(default_factory=list)
    totals: EstimateTotals = Field(default_factory=EstimateTotals)
    itemized: dict[str, float] = Field(default_factory=dict)
    per_unit: dict[str, float] = Field(default_factory=dict)
    batch: dict[str, float] = Field(default_factory=dict)
    action_items: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[Warn] = Field(default_factory=list)
    config_hash: str | None = None
    history_count: int = 0


class ConfidenceFactor(BaseModel):
    key: str
    label: str
    weight: float
    score: float
    contribution: float


class ConfidencePenalty(BaseModel):
    code: str
    points: float
    message: str


class ConfidenceDoc(BaseModel):
    score: int = Field(ge=0, le=100)
    factors: list[ConfidenceFactor] = Field(default_factory=list)
    penalties: list[ConfidencePenalty] = Field(default_factory=list)


class WorkspaceResponse(BaseModel):
    schema_version: SchemaVersion = 1
    project: ProjectSummary
    assets: list[AssetSummary] = Field(default_factory=list)
    active_run: RunState | None = None
    drawing: DrawingSlice = Field(default_factory=DrawingSlice)
    cad: CadSlice = Field(default_factory=CadSlice)
    comparison: ComparisonSlice = Field(default_factory=ComparisonSlice)
    estimate: EstimateSlice = Field(default_factory=EstimateSlice)
    confidence: ConfidenceDoc | None = None
    run_events_url: str | None = None
    generated_at: str | None = None


# --- §5.4 Drawing document -----------------------------------------------------


class ToleratedValue(BaseModel):
    model_config = ConfigDict(extra="ignore")

    value: str | float | None = None
    source: str | None = None
    confidence: float | None = None


class Tolerance(BaseModel):
    model_config = ConfigDict(extra="ignore")

    upper: float | None = None
    lower: float | None = None
    unit: str | None = None


class Dimension(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    kind: str
    value: float | None = None
    unit: str = "mm"
    unit_source: str = "drawing"
    value_mm: float | None = None
    tolerance: Tolerance | None = None
    raw_text: str | None = None
    bbox: BBox4 | None = None
    bbox_space: Literal["normalized"] = "normalized"
    feature_ref: str | None = None
    sources: list[str] = Field(default_factory=list)
    confidence: float = 0.5
    conflict_group: str | None = None
    axis: Literal["x", "y", "z"] | None = None
    is_datum: bool = False
    quantity: int | None = None
    through: bool | None = None
    depth: float | None = None
    countersink_major_diameter: float | None = None
    countersink_angle: float | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)


class HoleCallout(BaseModel):
    """A normalized grouped hole/countersink callout."""

    model_config = ConfigDict(extra="ignore")

    id: str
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
    bbox: BBox4 | None = None
    bbox_space: Literal["normalized"] = "normalized"
    sources: list[str] = Field(default_factory=list)
    confidence: float = 0.5
    evidence: dict[str, Any] = Field(default_factory=dict)


class Note(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    category: str = "general"
    text: str
    bbox: BBox4 | None = None
    bbox_space: Literal["normalized"] = "normalized"
    sources: list[str] = Field(default_factory=list)
    confidence: float = 0.5


class GdtItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    kind: str
    value: float | None = None
    unit: str = "mm"
    datums: list[str] = Field(default_factory=list)
    raw_text: str | None = None
    bbox: BBox4 | None = None
    bbox_space: Literal["normalized"] = "normalized"
    sources: list[str] = Field(default_factory=list)
    confidence: float = 0.5


class TextSpan(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str
    bbox: BBox4 | None = None
    font: str | None = None
    size: float | None = None


class PageDoc(BaseModel):
    model_config = ConfigDict(extra="ignore")

    page_no: int
    width_pt: float = 0.0
    height_pt: float = 0.0
    rotation: int = 0
    classification: str = "drawing"
    status: str = "ok"
    confidence: float = 0.0
    sources: list[str] = Field(default_factory=list)
    vlm_status: str = "skipped"
    dimensions: list[Dimension] = Field(default_factory=list)
    hole_groups: list[HoleCallout] = Field(default_factory=list)
    notes: list[Note] = Field(default_factory=list)
    gdt: list[GdtItem] = Field(default_factory=list)
    views: list[dict[str, Any]] = Field(default_factory=list)
    missing_required_views: list[str] = Field(default_factory=list)
    text_spans: list[TextSpan] = Field(default_factory=list)


class TitleBlockField(ToleratedValue):
    pass


class MaterialSpec(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    spec: str | None = None
    standard: str | None = None
    source: str | None = None
    confidence: float | None = None


class GeneralTolerance(BaseModel):
    model_config = ConfigDict(extra="ignore")

    linear: float | None = None
    angular: float | None = None
    unit: str | None = None
    source: str | None = None


class DrawingDocModel(BaseModel):
    """The normalized DrawingDoc stored in ``drawing_docs.data``."""

    model_config = ConfigDict(extra="ignore")

    schema_version: SchemaVersion = 1
    asset_id: str
    parser_version: str
    source: dict[str, Any] = Field(default_factory=dict)
    units: str = "unknown"
    units_source: str = "assumed"
    units_confidence: float = 0.0
    title_block: dict[str, TitleBlockField] = Field(default_factory=dict)
    material: MaterialSpec | None = None
    general_tolerance: GeneralTolerance | None = None
    title_block_conflicts: list[Warn] = Field(default_factory=list)
    filename_quantity: int | None = None
    bom_quantity: int | None = None
    qty_conflict: dict[str, Any] | None = None
    envelope: dict[str, Any] | None = None
    missing_required_views: list[str] = Field(default_factory=list)
    pages: list[PageDoc] = Field(default_factory=list)
    warnings: list[Warn] = Field(default_factory=list)
    confidence: float = 0.0


# --- §5.5 CAD document ---------------------------------------------------------


class Vec3(BaseModel):
    model_config = ConfigDict(extra="ignore")

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


class BBox(BaseModel):
    model_config = ConfigDict(extra="ignore")

    min: Vec3 = Field(default_factory=Vec3)
    max: Vec3 = Field(default_factory=Vec3)
    size: Vec3 = Field(default_factory=Vec3)


class MeshData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    format: str = "per_face_triangles"
    faces: list[dict[str, Any]] = Field(default_factory=list)
    truncated: bool = False
    vertex_count: int = 0
    triangle_count: int = 0


class Feature(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    type: str
    confidence: float = 0.0
    diameter_mm: float | None = None
    depth_mm: float | None = None
    quantity: int = 1
    axis: Vec3 | None = None
    location: Vec3 | None = None
    accessibility: str | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)
    review_state: str = "raw"
    subtype: str | None = None
    through: bool = False


class CadDocModel(BaseModel):
    """Stored CadDoc (mesh excluded from the workspace aggregate)."""

    model_config = ConfigDict(extra="ignore")

    schema_version: SchemaVersion = 1
    asset_id: str
    units: str = "mm"
    units_source: str = "step_header"
    bbox: BBox | None = None
    geometry: dict[str, Any] | None = None
    glb_url: str | None = None
    volume_mm3: float | None = None
    surface_area_mm2: float | None = None
    body_count: int = 1
    is_valid: bool = True
    import_warnings: list[Warn] = Field(default_factory=list)
    features: list[Feature] = Field(default_factory=list)
    mesh: MeshData | None = None


# --- §5.6 Settings --------------------------------------------------------------


class RatesModel(StrictModel):
    machine: float = Field(default=600.0, ge=0)
    labor: float = Field(default=400.0, ge=0)
    setup: float = Field(default=500.0, ge=0)
    tool_change: float = Field(default=150.0, ge=0)
    programming: float = Field(default=300.0, ge=0)
    inspection: float = Field(default=200.0, ge=0)
    finishing: float = Field(default=250.0, ge=0)
    deburr: float = Field(default=100.0, ge=0)


class PricingSettings(StrictModel):
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    rates: RatesModel = Field(default_factory=RatesModel)
    overhead_percent: float = Field(default=10.0, ge=0, le=100)
    margin_percent: float = Field(default=15.0, ge=0, le=100)
    contingency_percent: float = Field(default=5.0, ge=0, le=100)
    tax_percent: float = Field(default=0.0, ge=0, le=100)


class AllowancesModel(StrictModel):
    x: float = Field(default=2.0, ge=0)
    y: float = Field(default=2.0, ge=0)
    z: float = Field(default=2.0, ge=0)


class MaterialSettings(StrictModel):
    name: str = "Aluminum 6061"
    density_kg_m3: float = Field(default=2700.0, gt=0)
    price_per_kg: float | None = Field(default=420.0, ge=0)
    allowances_mm: AllowancesModel = Field(default_factory=AllowancesModel)


class AiSettings(StrictModel):
    provider: str = "nvidia_nim"
    model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    base_url: str = "https://integrate.api.nvidia.com/v1"
    api_key: str | None = Field(default=None, description="Write-only; never returned")
    api_key_configured: bool = False
    timeout_s: int = Field(default=90, ge=5, le=600)
    max_retries: int = Field(default=2, ge=0, le=10)
    vlm_policy: Literal["auto", "always", "raster_only", "off"] = "auto"
    max_pages: int = Field(default=12, ge=1, le=50)
    page_dpi: int = Field(default=200, ge=72, le=600)
    max_concurrency: int = Field(default=2, ge=1, le=8)


class AdvancedSettings(StrictModel):
    display_units: Literal["native", "mm", "inch"] = "native"
    min_feature_confidence: float = Field(default=0.5, ge=0, le=1)
    mesh_deflection: float = Field(default=0.25, gt=0, le=10)
    mesh_angle: float = Field(default=0.35, gt=0, le=5)
    log_verbosity: Literal["DEBUG", "INFO", "WARN"] = "INFO"


class SettingsModel(StrictModel):
    schema_version: SchemaVersion = 1
    pricing: PricingSettings = Field(default_factory=PricingSettings)
    material: MaterialSettings = Field(default_factory=MaterialSettings)
    ai: AiSettings = Field(default_factory=AiSettings)
    advanced: AdvancedSettings = Field(default_factory=AdvancedSettings)
    updated_at: str | None = None


class SettingsUpdate(StrictModel):
    """Partial update; each section is optional and replaced wholesale."""

    pricing: PricingSettings | None = None
    material: MaterialSettings | None = None
    ai: AiSettings | None = None
    advanced: AdvancedSettings | None = None


# --- Estimates ------------------------------------------------------------------


class EstimateRequest(StrictModel):
    quantity: int = Field(default=1, ge=1, le=100000)
    included_line_ids: list[str] | None = None


class ReestimateResponse(BaseModel):
    schema_version: SchemaVersion = 1
    estimate: EstimateSlice
    confidence: ConfidenceDoc | None = None
