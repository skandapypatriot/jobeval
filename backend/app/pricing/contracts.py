"""Local request contracts for live estimate recalculation.

These contracts intentionally live in the pricing package rather than the
shared domain schema.  They describe a per-request pricing view and must
never mutate the globally stored settings.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PricingRequestModel(BaseModel):
    """Base class for request-only pricing models."""

    model_config = ConfigDict(extra="forbid")


class MaterialOverride(PricingRequestModel):
    """Per-estimate material selection, density, and INR/kg rate."""

    name: str | None = Field(default=None, min_length=1)
    density_kg_m3: float | None = Field(default=None, gt=0)
    price_per_kg: float | None = Field(default=None, ge=0)


class EnvelopeOverride(PricingRequestModel):
    """Finished-part bounding envelope in millimetres."""

    x: float = Field(gt=0)
    y: float = Field(gt=0)
    z: float = Field(gt=0)


class ToleranceOverride(PricingRequestModel):
    """Per-estimate linear and angular tolerance."""

    linear_mm: float | None = Field(default=None, ge=0)
    angular_deg: float | None = Field(default=None, ge=0)


class EstimateOverrides(PricingRequestModel):
    """Effective overrides applied only while calculating one estimate."""

    material: MaterialOverride | None = None
    envelope: EnvelopeOverride | None = None
    tolerance: ToleranceOverride | None = None


class EstimateRecalculationRequest(PricingRequestModel):
    """Input accepted by ``POST /projects/{project_id}/estimate``.

    ``included_line_ids`` and ``included_operation_ids`` are intentionally
    independent: the former preserves the original checkbox contract while
    the latter can accept a previously excluded machining operation.
    """

    quantity: int = Field(default=1, ge=1, le=100000)
    included_line_ids: list[str] | None = None
    included_operation_ids: list[str] | None = None
    overrides: EstimateOverrides = Field(default_factory=EstimateOverrides)


__all__ = [
    "EnvelopeOverride",
    "EstimateOverrides",
    "EstimateRecalculationRequest",
    "MaterialOverride",
    "ToleranceOverride",
]
