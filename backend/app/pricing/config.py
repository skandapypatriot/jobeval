"""Pricing configuration: defaults, validation, hashing."""

from __future__ import annotations

from typing import Any

from app.domain.schemas import MaterialSettings, PricingSettings

DEFAULT_RATES: dict[str, float] = {
    "machine": 600.0,
    "labor": 400.0,
    "setup": 500.0,
    "tool_change": 150.0,
    "programming": 300.0,
    "inspection": 200.0,
    "finishing": 250.0,
    "deburr": 100.0,
}

LINE_GROUPS = {
    "material": "Material",
    "setup": "Setup",
    "machine": "Machining",
    "labor": "Machining",
    "tool_change": "Machining",
    "programming": "Setup",
    "inspection": "Inspection",
    "finishing": "Finishing",
    "deburr": "Finishing",
    "overhead": "Adjustments",
    "margin": "Adjustments",
    "contingency": "Adjustments",
    "tax": "Taxes",
}


def default_pricing() -> PricingSettings:
    return PricingSettings()


def default_material() -> MaterialSettings:
    return MaterialSettings()


def normalize_settings_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate/normalize a partial settings payload; returns full sections."""

    result: dict[str, Any] = {}
    if "pricing" in payload and payload["pricing"] is not None:
        result["pricing"] = PricingSettings(**payload["pricing"]).model_dump(mode="json")
    if "material" in payload and payload["material"] is not None:
        result["material"] = MaterialSettings(**payload["material"]).model_dump(mode="json")
    return result
