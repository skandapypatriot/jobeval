"""Pure, explainable estimate calculation in INR.

The estimator never changes stored settings.  Per-request material,
envelope, and tolerance overrides are folded into local effective values,
then every returned quantity, rate, formula, and provenance can be traced
back to those effective values.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.domain.schemas import (
    EstimateLine,
    EstimateTotals,
    MaterialSettings,
    PricingSettings,
    Warn,
)
from app.pricing.catalog import fallback_catalog_entry, find_catalog_entry

_MONEY = Decimal("0.01")
_REFERENCE_LINEAR_TOLERANCE_MM = 0.1
_REFERENCE_ANGULAR_TOLERANCE_DEG = 0.5
_ITEMIZED_KEYS = (
    "Material",
    "Setup",
    "Machining Ops",
    "Labor",
    "Overhead",
    "Margin",
    "Contingency",
    "Tax",
    "Total",
)
_DEFAULT_OPERATION_MINUTES = {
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


def money(value: float | None) -> float | None:
    if value is None:
        return None
    return float(Decimal(str(value)).quantize(_MONEY, rounding=ROUND_HALF_UP))


def _stock_volume_mm3(size: dict[str, float]) -> float:
    return max(0.0, size["x"]) * max(0.0, size["y"]) * max(0.0, size["z"])


def _override_data(overrides: Any) -> dict[str, Any]:
    if overrides is None:
        return {}
    if hasattr(overrides, "model_dump"):
        return overrides.model_dump(mode="python", exclude_unset=True)
    return dict(overrides)


def _override_section(overrides: Any, name: str) -> dict[str, Any]:
    section = _override_data(overrides).get(name)
    if section is None:
        return {}
    if hasattr(section, "model_dump"):
        return section.model_dump(mode="python", exclude_unset=True)
    return dict(section)


def _usable_envelope(size: dict[str, float] | None) -> bool:
    if not size:
        return False
    try:
        values = [float(size.get(axis, 0.0)) for axis in ("x", "y", "z")]
    except (TypeError, ValueError):
        return False
    return all(math.isfinite(value) and value > 0.0 for value in values)


def _operation_id(operation: dict[str, Any]) -> str:
    return str(operation.get("operation_id") or operation.get("id") or "").strip()


def _operation_minutes(operation: dict[str, Any]) -> float:
    for key in ("estimated_minutes", "minutes", "duration_min"):
        value = operation.get(key)
        if value is not None:
            try:
                return max(0.0, float(value))
            except (TypeError, ValueError):
                break
    operation_type = str(operation.get("type") or "profile_milling")
    return _DEFAULT_OPERATION_MINUTES.get(operation_type, 5.0)


def _operation_type(operation: dict[str, Any]) -> str:
    return str(operation.get("type") or "machining").replace("_", " ").title()


def _tolerance_values(plan: dict[str, Any], override: dict[str, Any]) -> tuple[float, float]:
    plan_tolerance = plan.get("tolerance")
    if not isinstance(plan_tolerance, dict):
        plan_tolerance = {}

    linear = override.get("linear_mm")
    if linear is None:
        linear = plan_tolerance.get("linear_mm", plan_tolerance.get("linear"))
    if linear is None:
        linear = _REFERENCE_LINEAR_TOLERANCE_MM

    angular = override.get("angular_deg")
    if angular is None:
        angular = plan_tolerance.get("angular_deg", plan_tolerance.get("angular"))
    if angular is None:
        angular = _REFERENCE_ANGULAR_TOLERANCE_DEG

    return max(0.0, float(linear)), max(0.0, float(angular))


def _time_factors(linear_mm: float, angular_deg: float) -> tuple[float, float]:
    """Return machining and labor multipliers for the requested tolerance.

    A tighter-than-reference tolerance adds time; a looser tolerance never
    reduces the catalog estimate below one.  The factors are deliberately
    simple so a reviewer can reproduce them from the response metadata.
    """

    linear_ratio = (
        _REFERENCE_LINEAR_TOLERANCE_MM / linear_mm
        if linear_mm > 0.0
        else _REFERENCE_LINEAR_TOLERANCE_MM / 0.001
    )
    angular_ratio = (
        _REFERENCE_ANGULAR_TOLERANCE_DEG / angular_deg
        if angular_deg > 0.0
        else _REFERENCE_ANGULAR_TOLERANCE_DEG / 0.001
    )
    machining = 1.0 + 0.6 * (linear_ratio - 1.0) + 0.4 * (angular_ratio - 1.0)
    labor = 1.0 + 0.4 * (linear_ratio - 1.0) + 0.2 * (angular_ratio - 1.0)
    return min(3.0, max(1.0, machining)), min(2.0, max(1.0, labor))


def _itemized_category(line: EstimateLine) -> str | None:
    if line.id == "material":
        return "Material"
    if line.id in {"setup", "programming"}:
        return "Setup"
    if line.id.startswith("operation:") or line.id == "tool_change":
        return "Machining Ops"
    if line.id in {"labor", "inspection", "deburr"}:
        return "Labor"
    return None


def estimate(
    *,
    basis: str,
    bbox_size_mm: dict[str, float] | None,
    material: MaterialSettings,
    pricing: PricingSettings,
    plan: dict[str, Any],
    quantity: int,
    included_line_ids: list[str] | None = None,
    included_operation_ids: list[str] | None = None,
    overrides: Any | None = None,
) -> dict[str, Any]:
    """Compute an INR quote.

    ``included_line_ids`` carries the original checkbox state and ``None``
    means all normally priced lines are included.  ``included_operation_ids``
    independently accepts operation IDs, including operations that were
    previously excluded for low confidence.  ``overrides`` is request-local
    and never mutates ``material``, ``pricing``, or any global setting.
    """

    quantity = max(1, int(quantity))
    warnings: list[Warn] = []
    lines: list[EstimateLine] = []

    material_override = _override_section(overrides, "material")
    envelope_override = _override_section(overrides, "envelope")
    tolerance_override = _override_section(overrides, "tolerance")

    # --- Effective material ------------------------------------------------------
    override_name = material_override.get("name")
    material_name = str(override_name if override_name is not None else material.name)
    selected_catalog = find_catalog_entry(material_name)
    global_catalog = find_catalog_entry(material.name)
    if selected_catalog is not None and global_catalog is not None:
        material_changed = selected_catalog.name != global_catalog.name
    else:
        material_changed = material_name.strip().casefold() != material.name.strip().casefold()

    density_override = material_override.get("density_kg_m3")
    density_is_explicit = density_override is not None
    price_override = material_override.get("price_per_kg")
    price_is_explicit = "price_per_kg" in material_override and price_override is not None

    # A name change to a known catalog material supplies canonical properties
    # for any omitted density/rate. Explicit request values always win.
    use_catalog_properties = (
        override_name is not None and material_changed and selected_catalog is not None
    )
    if density_is_explicit:
        material_density = float(density_override)
        density_source = "request.overrides.material.density_kg_m3"
    elif use_catalog_properties:
        assert selected_catalog is not None
        material_density = selected_catalog.density_kg_m3
        density_source = f"catalog:{selected_catalog.name} density_kg_m3"
    else:
        material_density = float(material.density_kg_m3)
        density_source = "settings.material.density_kg_m3"

    if price_is_explicit:
        material_price = float(price_override)
        price_source = "request.overrides.material.price_per_kg"
    elif use_catalog_properties:
        assert selected_catalog is not None
        material_price = selected_catalog.price_per_kg
        price_source = (
            f"catalog:{selected_catalog.name} ({selected_catalog.price_per_kg:.2f} INR/kg)"
        )
    else:
        material_price = material.price_per_kg
        price_source = "settings.material.price_per_kg"
    material_price = None if material_price is None else float(material_price)

    catalog_defaulted: list[str] = []
    if use_catalog_properties:
        assert selected_catalog is not None
        if not density_is_explicit:
            catalog_defaulted.append(f"density {selected_catalog.density_kg_m3:.2f} kg/m³")
        if not price_is_explicit:
            catalog_defaulted.append(f"rate {selected_catalog.price_per_kg:.2f} INR/kg")
        if catalog_defaulted:
            warnings.append(
                Warn(
                    code="MATERIAL_CATALOG_DEFAULTS_APPLIED",
                    message=(
                        f"Material override selected {selected_catalog.name}; omitted "
                        f"{' and '.join(catalog_defaulted)} were resolved from the documented "
                        "catalog defaults."
                    ),
                    action="review_material_properties",
                    severity="medium",
                )
            )
    elif override_name is not None and material_changed:
        retained: list[str] = []
        if not density_is_explicit:
            retained.append(f"density {material.density_kg_m3:.2f} kg/m³")
        if not price_is_explicit:
            retained.append(
                "price "
                + (
                    f"{material.price_per_kg:.2f} INR/kg"
                    if material.price_per_kg is not None
                    else "from the fallback catalog"
                )
            )
        if retained:
            warnings.append(
                Warn(
                    code="MATERIAL_CATALOG_FALLBACK",
                    message=(
                        f"Material override {material_name!r} did not match a catalog material; "
                        f"retained the previous setting for omitted {', '.join(retained)}. "
                        "Review the material properties."
                    ),
                    action="review_material_properties",
                    severity="medium",
                )
            )

    catalog_price_used = use_catalog_properties and not price_is_explicit
    if catalog_price_used or material_price is None:
        if catalog_price_used:
            assert selected_catalog is not None
            catalog_entry, exact_match = selected_catalog, True
        else:
            catalog_entry, exact_match = fallback_catalog_entry(material_name)
        material_price = catalog_entry.price_per_kg
        price_source = f"catalog:{catalog_entry.name} ({catalog_entry.price_per_kg:.2f} INR/kg)"
        if exact_match:
            message = (
                f"No user-selected price was supplied for {material_name}; using the documented "
                f"{catalog_entry.name} catalog rate of {catalog_entry.price_per_kg:.2f} INR/kg."
            )
        else:
            message = (
                f"No user-selected price or catalog match was supplied for {material_name}; "
                f"using the documented fallback rate for {catalog_entry.name} at "
                f"{catalog_entry.price_per_kg:.2f} INR/kg."
            )
        warnings.append(
            Warn(
                code="MATERIAL_PRICE_MISSING",
                message=message,
                action="set_material_price",
                severity="medium",
            )
        )

    # --- Effective stock envelope ------------------------------------------------
    if envelope_override:
        if not _usable_envelope(envelope_override):
            raise ValueError("overrides.envelope must contain positive x, y, and z dimensions")
        envelope = {axis: float(envelope_override[axis]) for axis in ("x", "y", "z")}
        envelope_source = "request.overrides.envelope"
    elif _usable_envelope(bbox_size_mm):
        envelope = {axis: float(bbox_size_mm[axis]) for axis in ("x", "y", "z")}
        envelope_source = "analysis.bounding_envelope"
    else:
        envelope = None
        envelope_source = None

    allowances = material.allowances_mm.model_dump()
    if envelope is None:
        required = {axis: 0.0 for axis in ("x", "y", "z")}
        warnings.append(
            Warn(
                code="GEOMETRY_SIZE_UNKNOWN",
                message=(
                    "No usable part size is known (no CAD bbox, drawing envelope, or envelope "
                    "override); raw billet material cost cannot be calculated."
                ),
                severity="high",
            )
        )
    else:
        required = {
            axis: max(0.0, envelope[axis]) + 2.0 * float(allowances[axis])
            for axis in ("x", "y", "z")
        }
    stock_volume = _stock_volume_mm3(required)
    stock_mass_kg = stock_volume * material_density / 1_000_000_000.0

    # --- Raw billet material -----------------------------------------------------
    material_subtotal = (
        stock_mass_kg * material_price * quantity
        if envelope is not None and material_price is not None
        else None
    )
    lines.append(
        EstimateLine(
            id="material",
            group="Material",
            label=(
                f"Material ({material_name}, stock "
                f"{required['x']:.0f}×{required['y']:.0f}×{required['z']:.0f} mm)"
            ),
            quantity=round(stock_mass_kg, 4) * quantity,
            unit="kg",
            rate=material_price,
            subtotal=money(material_subtotal),
            checked=True,
            editable=True,
            formula="stock_volume_mm³ × density ÷ 1e9 × price_per_kg × quantity",
            provenance=(
                f"raw billet; density={density_source}; price={price_source}; "
                f"envelope={envelope_source or 'unknown'}"
            ),
        )
    )

    # --- Tolerance-driven machining and labor time -------------------------------
    linear_mm, angular_deg = _tolerance_values(plan, tolerance_override)
    machining_factor, labor_factor = _time_factors(linear_mm, angular_deg)

    # --- Merge planned and excluded operations -----------------------------------
    operations_by_id: dict[str, dict[str, Any]] = {}
    operation_order: list[str] = []
    for raw_operation in plan.get("operations", []) or []:
        if not isinstance(raw_operation, dict):
            continue
        operation = dict(raw_operation)
        op_id = _operation_id(operation)
        if not op_id:
            continue
        operations_by_id[op_id] = operation
        operation_order.append(op_id)

    excluded_records: dict[str, dict[str, Any]] = {}
    for raw_excluded in plan.get("excluded_operations", []) or []:
        if not isinstance(raw_excluded, dict):
            continue
        excluded = dict(raw_excluded)
        op_id = _operation_id(excluded)
        if not op_id:
            continue
        existing = operations_by_id.get(op_id, {})
        merged = dict(excluded)
        for key, value in existing.items():
            if merged.get(key) is None:
                merged[key] = value
        operations_by_id[op_id] = merged
        excluded_records[op_id] = merged
        if op_id not in operation_order:
            operation_order.append(op_id)

    auto_costed_ids = {
        op_id
        for op_id, operation in operations_by_id.items()
        if bool(operation.get("auto_costed", True))
    }
    for op_id, operation in list(operations_by_id.items()):
        if op_id not in auto_costed_ids:
            excluded_records.setdefault(
                op_id,
                {
                    **operation,
                    "reason": operation.get("reason", "below costing confidence threshold"),
                },
            )

    requested_operation_ids = {
        str(op_id).strip().removeprefix("operation:")
        for op_id in (included_operation_ids or [])
        if op_id
    }
    requested_line_ids = {str(line_id).strip() for line_id in (included_line_ids or []) if line_id}
    line_requested_operation_ids = {
        op_id
        for op_id in operations_by_id
        if op_id in requested_line_ids or f"operation:{op_id}" in requested_line_ids
    }
    forced_operation_ids = requested_operation_ids | line_requested_operation_ids
    unknown_operation_ids = forced_operation_ids - set(operations_by_id)
    if unknown_operation_ids:
        warnings.append(
            Warn(
                code="OPERATION_NOT_FOUND",
                message=(
                    "Requested operation(s) were not present in the manufacturing plan: "
                    + ", ".join(sorted(unknown_operation_ids))
                    + "."
                ),
                severity="medium",
            )
        )

    selected_operations: list[tuple[str, dict[str, Any], bool]] = []
    for op_id in operation_order:
        operation = operations_by_id[op_id]
        was_excluded = op_id in excluded_records
        accepted = not was_excluded or op_id in forced_operation_ids
        if accepted:
            selected_operations.append((op_id, operation, was_excluded))

    # --- Machining operations -----------------------------------------------------
    machine_rate = float(pricing.rates.machine)
    for op_id, operation, was_excluded in selected_operations:
        base_minutes = _operation_minutes(operation)
        adjusted_minutes = base_minutes * machining_factor
        subtotal = adjusted_minutes / 60.0 * machine_rate * quantity
        confidence = operation.get("confidence")
        confidence_text = f", confidence {float(confidence):.2f}" if confidence is not None else ""
        status_text = "accepted excluded operation" if was_excluded else "planned operation"
        lines.append(
            EstimateLine(
                id=f"operation:{op_id}",
                group="Machining",
                label=_operation_type(operation),
                quantity=adjusted_minutes * quantity,
                unit="min",
                rate=machine_rate,
                subtotal=money(subtotal),
                checked=True,
                editable=False,
                formula=("minutes × machining_tolerance_factor ÷ 60 × machine_rate × quantity"),
                provenance=(
                    f"operation {op_id} ({status_text}{confidence_text}); "
                    f"tolerance factor {machining_factor:.3f}"
                ),
            )
        )

    # --- Support times -------------------------------------------------------------
    auto_tools = {
        str(operations_by_id[op_id].get("tool") or "default_tool")
        for op_id in auto_costed_ids
        if op_id in operations_by_id
    }
    accepted_extra_tools = {
        str(operation.get("tool") or "default_tool")
        for op_id, operation, was_excluded in selected_operations
        if was_excluded
    } - auto_tools
    tool_change_minutes = float(plan.get("total_tool_change_time_min", 0.0)) + (
        0.25 * len(accepted_extra_tools)
    )
    accepted_extra_count = sum(1 for _, _, was_excluded in selected_operations if was_excluded)
    inspection_minutes = float(plan.get("total_inspection_time_min", 0.0)) + (
        2.0 * accepted_extra_count
    )
    support = {
        "setup": (
            float(plan.get("total_setup_time_min", 0.0)),
            float(pricing.rates.setup),
            "total_setup_time_min",
            1.0,
        ),
        "tool_change": (
            tool_change_minutes,
            float(pricing.rates.tool_change),
            "total_tool_change_time_min",
            1.0,
        ),
        "programming": (
            float(plan.get("total_programming_time_min", 15.0)),
            float(pricing.rates.programming),
            "assumed 15 min",
            1.0,
        ),
        "inspection": (
            inspection_minutes,
            float(pricing.rates.inspection),
            "total_inspection_time_min",
            1.0,
        ),
        "deburr": (
            float(plan.get("total_deburr_time_min", 5.0)),
            float(pricing.rates.deburr),
            "assumed 5 min",
            1.0,
        ),
        "labor": (
            float(plan.get("total_labor_time_min", 10.0)),
            float(pricing.rates.labor),
            "assumed 10 min",
            labor_factor,
        ),
    }
    for key, (base_minutes, rate, source, time_factor) in support.items():
        minutes = base_minutes * time_factor
        subtotal = minutes / 60.0 * rate * quantity
        lines.append(
            EstimateLine(
                id=key,
                group={"setup": "Setup", "programming": "Setup"}.get(key, key.title()),
                label=key.replace("_", " ").title(),
                quantity=minutes * quantity,
                unit="min",
                rate=rate,
                subtotal=money(subtotal),
                checked=True,
                editable=True,
                formula="minutes × time_factor ÷ 60 × rate × quantity",
                provenance=f"pricing.{key} ({source}); time factor {time_factor:.3f}",
            )
        )

    # --- Checkbox application ------------------------------------------------------
    if included_line_ids is not None:
        included = set(included_line_ids)
        for line in lines:
            line.checked = line.id in included
    for op_id in forced_operation_ids:
        operation_line = next((line for line in lines if line.id == f"operation:{op_id}"), None)
        if operation_line is not None:
            operation_line.checked = True

    priced_lines = [line for line in lines if line.checked and line.subtotal is not None]
    base = sum(float(line.subtotal) for line in priced_lines)
    overhead = base * float(pricing.overhead_percent) / 100.0
    margin = (base + overhead) * float(pricing.margin_percent) / 100.0
    contingency = (base + overhead + margin) * float(pricing.contingency_percent) / 100.0
    subtotal_before_tax = base + overhead + margin + contingency
    tax = subtotal_before_tax * float(pricing.tax_percent) / 100.0
    total = subtotal_before_tax + tax

    for line_id, label, value, formula in (
        ("overhead", "Overhead", overhead, "base × overhead_percent"),
        ("margin", "Margin", margin, "(base + overhead) × margin_percent"),
        (
            "contingency",
            "Contingency",
            contingency,
            "(base + overhead + margin) × contingency_percent",
        ),
        ("tax", "Tax", tax, "subtotal × tax_percent"),
    ):
        lines.append(
            EstimateLine(
                id=line_id,
                group="Taxes" if line_id == "tax" else "Adjustments",
                label=label,
                quantity=1.0,
                unit="percent",
                rate=None,
                subtotal=money(value),
                checked=True,
                editable=False,
                formula=formula,
                provenance=f"pricing.{line_id}_percent",
            )
        )

    totals = EstimateTotals(
        base=money(base) or 0.0,
        overhead=money(overhead) or 0.0,
        margin=money(margin) or 0.0,
        contingency=money(contingency) or 0.0,
        tax=money(tax) or 0.0,
        total=money(total) or 0.0,
    )

    # --- Action items for operations that remain excluded -------------------------
    action_items: list[dict[str, Any]] = []
    remaining_excluded_ids = [
        op_id
        for op_id in operation_order
        if op_id in excluded_records and op_id not in forced_operation_ids
    ]
    for op_id in remaining_excluded_ids:
        operation = excluded_records[op_id]
        adjusted_minutes = _operation_minutes(operation) * machining_factor
        unit_price = adjusted_minutes / 60.0 * machine_rate
        action_items.append(
            {
                "id": f"include-operation:{op_id}",
                "code": "INCLUDE_OPERATION",
                "type": "include_operation",
                "action": "include_operation",
                "action_label": "Include operation",
                "actionable": True,
                "operation_id": op_id,
                "label": f"Include {_operation_type(operation)} ({op_id})",
                "title": f"Include {_operation_type(operation)} ({op_id})",
                "message": str(operation.get("reason") or "Confirm this operation to price it."),
                "severity": "medium",
                "suggested_inr": money(unit_price * quantity),
                "suggested_batch_inr": money(unit_price * quantity),
                "suggested_unit_inr": money(unit_price),
                "suggested_price_inr": money(unit_price),
                "reason": operation.get("reason"),
                "confidence": operation.get("confidence"),
            }
        )

    category_values = {key: 0.0 for key in _ITEMIZED_KEYS[:4]}
    for line in priced_lines:
        category = _itemized_category(line)
        if category is not None:
            category_values[category] += float(line.subtotal)
    itemized = {
        "Material": money(category_values["Material"]) or 0.0,
        "Setup": money(category_values["Setup"]) or 0.0,
        "Machining Ops": money(category_values["Machining Ops"]) or 0.0,
        "Labor": money(category_values["Labor"]) or 0.0,
        "Overhead": money(overhead) or 0.0,
        "Margin": money(margin) or 0.0,
        "Contingency": money(contingency) or 0.0,
        "Tax": money(tax) or 0.0,
        "Total": money(total) or 0.0,
    }
    batch_totals = {"total": money(total) or 0.0}
    per_unit_totals = {"total": money(total / quantity) or 0.0}

    if remaining_excluded_ids:
        warnings.append(
            Warn(
                code="OPERATIONS_EXCLUDED",
                message=(
                    f"{len(remaining_excluded_ids)} operation(s) remain unpriced; use the returned "
                    "include_operation action to add their authoritative INR price."
                ),
                severity="medium",
            )
        )
    if any(line.checked and line.subtotal is None for line in lines):
        warnings.append(
            Warn(
                code="UNPRICED_LINES",
                message="Some included lines have no price; the total is a lower bound.",
                severity="medium",
            )
        )
    if not selected_operations:
        warnings.append(
            Warn(
                code="NO_OPERATIONS",
                message="No machining operations were planned from the available data.",
                severity="medium",
            )
        )

    return {
        "basis": basis,
        "quantity": quantity,
        "currency": pricing.currency,
        "lines": lines,
        "totals": totals,
        "itemized": itemized,
        "per_unit": per_unit_totals,
        "batch": batch_totals,
        "action_items": action_items,
        "stock": {
            "required_mm": {axis: round(value, 3) for axis, value in required.items()},
            "volume_mm3": round(stock_volume, 2),
            "mass_kg": round(stock_mass_kg, 5),
            "density_kg_m3": material_density,
            "density_source": density_source,
            "material_name": material_name,
            "price_per_kg": money(material_price),
            "price_source": price_source,
            "envelope_source": envelope_source,
        },
        "material": {
            "name": material_name,
            "density_kg_m3": material_density,
            "density_source": density_source,
            "price_per_kg": money(material_price),
            "price_source": price_source,
        },
        "tolerance": {
            "linear_mm": linear_mm,
            "angular_deg": angular_deg,
            "machining_time_factor": round(machining_factor, 6),
            "labor_time_factor": round(labor_factor, 6),
            "formula": (
                "time_factor = 1 + weight × (reference_tolerance ÷ requested_tolerance - 1), "
                "clamped to [1, cap]"
            ),
        },
        "warnings": warnings,
    }
