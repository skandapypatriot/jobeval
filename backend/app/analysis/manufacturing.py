"""3-axis milling operation planning with reviewable low-confidence actions."""

from __future__ import annotations

import hashlib
from typing import Any

from app.domain.schemas import CadDocModel, Feature

_OPERATION_BY_FEATURE: dict[str, tuple[str, str]] = {
    "through_hole": ("drilling", "drill"),
    "blind_hole": ("drilling", "drill"),
    "counterbore": ("counterboring", "counterbore_tool"),
    "countersink": ("countersinking", "countersink_tool"),
    "tapped_hole": ("tapping", "tap"),
    "reamed_hole": ("reaming", "reamer"),
    "cylindrical_bore": ("boring", "boring_bar"),
    "rectangular_pocket": ("pocket_milling", "end_mill"),
    "circular_pocket": ("pocket_milling", "end_mill"),
    "complex_pocket": ("pocket_milling", "end_mill"),
    "open_slot": ("slot_milling", "end_mill"),
    "closed_slot": ("slot_milling", "end_mill"),
    "step": ("profile_milling", "end_mill"),
    "chamfer": ("chamfering", "chamfer_tool"),
    "fillet": ("profile_milling", "ball_end_mill"),
}

_BASE_MINUTES = {
    "drilling": 1.5,
    "counterboring": 2.0,
    "countersinking": 1.5,
    "tapping": 3.0,
    "reaming": 2.0,
    "boring": 2.5,
    "chamfering": 1.5,
    "pocket_milling": 8.0,
    "slot_milling": 5.0,
    "profile_milling": 5.0,
}

COSTING_CONFIDENCE_THRESHOLD = 0.75
SUGGESTED_MACHINE_RATE_INR_PER_HOUR = 600.0


def _operation_id(feature_id: str, operation_type: str) -> str:
    digest = hashlib.sha1(f"{operation_type}|{feature_id}".encode()).hexdigest()[:8].upper()
    return f"OP-{digest}"


def _suggested_price(minutes: float) -> tuple[float, dict[str, Any]]:
    """Return a transparent per-operation machine-time suggestion in INR."""

    rate = SUGGESTED_MACHINE_RATE_INR_PER_HOUR
    price = round(max(0.0, minutes) / 60.0 * rate, 2)
    basis = {
        "currency": "INR",
        "method": "generic_machine_time",
        "machine_rate_inr_per_hour": rate,
        "estimated_minutes": round(minutes, 2),
        "quantity": 1,
        "scope": "per_operation_per_unit",
        "excludes": [
            "material",
            "setup",
            "tooling",
            "programming",
            "inspection",
            "overhead",
            "margin",
            "tax",
        ],
        "authoritative": False,
        "note": (
            "Review suggestion only; the pricing layer recalculates authoritative INR "
            "values with current settings."
        ),
    }
    return price, basis


def plan(
    features: list[Feature],
    cad: CadDocModel | None,
    *,
    min_confidence: float,
    basis: str = "cad",
) -> dict[str, Any]:
    """Group features into setups/operations and expose excluded work as actions.

    Every recognized feature receives a deterministic operation id, even when it
    is too uncertain to auto-cost.  Excluded operations are actionable review
    items with a suggested INR machine-time value and an explicit pricing basis.
    """

    low_confidence = [f.id for f in features if f.confidence < min_confidence]
    costing_threshold = max(COSTING_CONFIDENCE_THRESHOLD, float(min_confidence))

    groups: dict[str, list[Feature]] = {"Z": [], "X": [], "Y": [], "OTHER": []}
    for feature in features:
        axis = feature.axis or {"x": 0.0, "y": 0.0, "z": 1.0}
        if hasattr(axis, "model_dump"):
            axis = axis.model_dump()
        x, y, z = abs(axis.get("x", 0)), abs(axis.get("y", 0)), abs(axis.get("z", 0))
        if z >= max(x, y):
            groups["Z"].append(feature)
        elif x >= y:
            groups["X"].append(feature)
        else:
            groups["Y"].append(feature)

    setups: list[dict[str, Any]] = []
    setup_by_feature: dict[str, str] = {}
    for key, orientation in (
        ("Z", {"x": 0, "y": 0, "z": 1}),
        ("X", {"x": 1, "y": 0, "z": 0}),
        ("Y", {"x": 0, "y": 1, "z": 0}),
    ):
        if not groups[key]:
            continue
        setup_id = f"S-{key}"
        setups.append(
            {
                "setup_id": setup_id,
                "orientation": orientation,
                "feature_ids": [f.id for f in groups[key]],
                "description": f"{key}-axis setup",
            }
        )
        for feature in groups[key]:
            setup_by_feature[feature.id] = setup_id
    if not setups:
        setups.append(
            {
                "setup_id": "S-Z",
                "orientation": {"x": 0, "y": 0, "z": 1},
                "feature_ids": [],
                "description": "Default setup - no machining features",
            }
        )

    operations: list[dict[str, Any]] = []
    for feature in features:
        operation_type, tool = _OPERATION_BY_FEATURE.get(
            feature.type, ("profile_milling", "end_mill")
        )
        size = float(feature.diameter_mm or feature.depth_mm or 10.0)
        base = _BASE_MINUTES.get(operation_type, 4.0)
        minutes = round(base * max(0.5, min(3.0, size / 10.0)), 2)
        auto_costed = feature.confidence >= costing_threshold
        if feature.confidence < min_confidence:
            status = "excluded"
        elif auto_costed:
            status = "confirmed"
        else:
            status = "candidate"
        operations.append(
            {
                "operation_id": _operation_id(feature.id, operation_type),
                "type": operation_type,
                "feature_ids": [feature.id],
                "setup_id": setup_by_feature.get(feature.id, setups[0]["setup_id"]),
                "orientation": next(
                    (
                        s["orientation"]
                        for s in setups
                        if s["setup_id"] == setup_by_feature.get(feature.id)
                    ),
                    setups[0]["orientation"],
                ),
                "estimated_minutes": minutes,
                "tool": tool,
                "confidence": feature.confidence,
                "status": status,
                "auto_costed": auto_costed,
                "basis": basis,
            }
        )

    costed = [op for op in operations if op["auto_costed"]]
    cutting_time = sum(op["estimated_minutes"] for op in costed)
    setup_time = len(setups) * 30.0
    tool_change_time = len({op["tool"] for op in costed}) * 0.25
    inspection_time = len(costed) * 2.0

    excluded: list[dict[str, Any]] = []
    for operation in operations:
        if operation["auto_costed"]:
            continue
        confidence = float(operation["confidence"])
        if confidence < min_confidence:
            reason = (
                f"confidence {confidence:.2f} is below extraction threshold {min_confidence:.2f}"
            )
        else:
            reason = (
                f"confidence {confidence:.2f} is below auto-costing threshold "
                f"{costing_threshold:.2f}"
            )
        suggested_price, pricing_basis = _suggested_price(float(operation["estimated_minutes"]))
        excluded.append(
            {
                "operation_id": operation["operation_id"],
                "type": operation["type"],
                "feature_ids": operation["feature_ids"],
                "reason": reason,
                "confidence": confidence,
                "action": "include_operation",
                "suggested_price_inr": suggested_price,
                "pricing_basis": pricing_basis,
            }
        )

    return {
        "machine": "generic_3axis",
        "machine_axis_count": 3,
        "setups": setups,
        "operations": operations,
        "excluded_operations": excluded,
        "action_items": [dict(item) for item in excluded],
        "low_confidence_feature_ids": low_confidence,
        "total_cutting_time_min": round(cutting_time, 2),
        "total_setup_time_min": round(setup_time, 2),
        "total_tool_change_time_min": round(tool_change_time, 2),
        "total_inspection_time_min": round(inspection_time, 2),
        "total_estimated_time_min": round(
            cutting_time + setup_time + tool_change_time + inspection_time,
            2,
        ),
    }
