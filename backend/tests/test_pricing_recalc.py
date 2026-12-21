"""Focused tests for live INR estimate recalculation."""

from __future__ import annotations

import pytest

from app.domain.schemas import MaterialSettings, PricingSettings
from app.pricing import estimator
from app.pricing.contracts import EstimateRecalculationRequest


def _pricing() -> PricingSettings:
    return PricingSettings(
        overhead_percent=0,
        margin_percent=0,
        contingency_percent=0,
        tax_percent=0,
    )


def _plan(*, excluded: bool = False) -> dict:
    operation = {
        "operation_id": "OP-1",
        "type": "drilling",
        "estimated_minutes": 10.0,
        "tool": "drill",
        "confidence": 0.6 if excluded else 0.9,
        "auto_costed": not excluded,
    }
    return {
        "operations": [operation],
        "excluded_operations": (
            [
                {
                    "operation_id": "OP-1",
                    "type": "drilling",
                    "reason": "confidence below threshold",
                    "confidence": 0.6,
                    # A drawing-system provisional value must not become the
                    # authoritative engine price.
                    "suggested_inr": 1.0,
                }
            ]
            if excluded
            else []
        ),
        "total_setup_time_min": 0.0,
        "total_tool_change_time_min": 0.0,
        "total_inspection_time_min": 0.0,
        "total_labor_time_min": 10.0,
    }


def test_material_cost_uses_dimensions_and_catalog_fallback() -> None:
    result = estimator.estimate(
        basis="cad",
        bbox_size_mm={"x": 100, "y": 50, "z": 20},
        material=MaterialSettings(name="Al 6061", density_kg_m3=2700, price_per_kg=None),
        pricing=_pricing(),
        plan=_plan(),
        quantity=1,
    )

    material_line = next(line for line in result["lines"] if line.id == "material")
    assert material_line.subtotal is not None
    assert material_line.subtotal > 0
    assert result["stock"]["mass_kg"] > 0
    assert "catalog" in (material_line.provenance or "").lower()
    assert "MATERIAL_PRICE_MISSING" in {warning.code for warning in result["warnings"]}
    assert "GEOMETRY_SIZE_UNKNOWN" not in {warning.code for warning in result["warnings"]}


def test_material_and_envelope_overrides_are_local_and_drive_stock() -> None:
    material = MaterialSettings(name="Aluminum 6061", density_kg_m3=2700, price_per_kg=420)
    result = estimator.estimate(
        basis="cad",
        bbox_size_mm={"x": 100, "y": 50, "z": 20},
        material=material,
        pricing=_pricing(),
        plan=_plan(),
        quantity=1,
        overrides={
            "material": {
                "name": "Stainless Steel 304",
                "density_kg_m3": 7900,
                "price_per_kg": 500,
            },
            "envelope": {"x": 200, "y": 100, "z": 40},
        },
    )

    assert material.name == "Aluminum 6061"
    assert material.density_kg_m3 == 2700
    assert material.price_per_kg == 420
    assert result["stock"]["required_mm"] == {"x": 204.0, "y": 104.0, "z": 44.0}
    assert result["stock"]["density_kg_m3"] == 7900
    assert result["stock"]["density_source"] == "request.overrides.material.density_kg_m3"
    assert result["stock"]["price_per_kg"] == 500
    assert result["stock"]["price_source"] == "request.overrides.material.price_per_kg"
    material_line = next(line for line in result["lines"] if line.id == "material")
    assert "Stainless Steel 304" in material_line.label
    assert material_line.subtotal is not None
    assert material_line.subtotal > 0
    assert "MATERIAL_CATALOG_DEFAULTS_APPLIED" not in {
        warning.code for warning in result["warnings"]
    }


def test_material_name_override_uses_catalog_properties_when_omitted() -> None:
    material = MaterialSettings(name="Aluminum 6061", density_kg_m3=2700, price_per_kg=420)
    result = estimator.estimate(
        basis="cad",
        bbox_size_mm={"x": 100, "y": 50, "z": 20},
        material=material,
        pricing=_pricing(),
        plan=_plan(),
        quantity=1,
        overrides={"material": {"name": "Stainless Steel 304"}},
    )

    assert material.density_kg_m3 == 2700
    assert material.price_per_kg == 420
    assert result["stock"]["density_kg_m3"] == 8000
    assert result["stock"]["price_per_kg"] == 320
    assert result["stock"]["density_source"].startswith("catalog:Stainless Steel 304")
    assert result["stock"]["price_source"].startswith("catalog:Stainless Steel 304")
    codes = {warning.code for warning in result["warnings"]}
    assert "MATERIAL_CATALOG_DEFAULTS_APPLIED" in codes
    assert "MATERIAL_PRICE_MISSING" in codes
    material_line = next(line for line in result["lines"] if line.id == "material")
    assert "catalog:Stainless Steel 304" in (material_line.provenance or "")


def test_batch_and_per_unit_totals_scale_with_quantity() -> None:
    kwargs = {
        "basis": "cad",
        "bbox_size_mm": {"x": 100, "y": 50, "z": 20},
        "material": MaterialSettings(),
        "pricing": _pricing(),
        "plan": _plan(),
    }
    one = estimator.estimate(**kwargs, quantity=1)
    four = estimator.estimate(**kwargs, quantity=4)

    assert four["batch"]["total"] == pytest.approx(one["batch"]["total"] * 4, abs=0.02)
    assert four["per_unit"]["total"] == pytest.approx(one["per_unit"]["total"], abs=0.02)
    assert set(four["itemized"]) == {
        "Material",
        "Setup",
        "Machining Ops",
        "Labor",
        "Overhead",
        "Margin",
        "Contingency",
        "Tax",
        "Total",
    }
    assert four["itemized"]["Total"] == four["batch"]["total"]


def test_tolerance_override_changes_machining_and_labor_time() -> None:
    common = {
        "basis": "cad",
        "bbox_size_mm": {"x": 100, "y": 50, "z": 20},
        "material": MaterialSettings(),
        "pricing": _pricing(),
        "plan": _plan(),
        "quantity": 1,
    }
    loose = estimator.estimate(
        **common,
        overrides={"tolerance": {"linear_mm": 1.0, "angular_deg": 1.0}},
    )
    tight = estimator.estimate(
        **common,
        overrides={"tolerance": {"linear_mm": 0.01, "angular_deg": 0.1}},
    )

    assert tight["tolerance"]["machining_time_factor"] > loose["tolerance"]["machining_time_factor"]
    assert tight["tolerance"]["labor_time_factor"] > loose["tolerance"]["labor_time_factor"]
    assert tight["itemized"]["Machining Ops"] > loose["itemized"]["Machining Ops"]
    assert tight["itemized"]["Labor"] > loose["itemized"]["Labor"]
    assert tight["batch"]["total"] > loose["batch"]["total"]


def test_including_excluded_operation_recalculates_immediately() -> None:
    common = {
        "basis": "cad",
        "bbox_size_mm": {"x": 100, "y": 50, "z": 20},
        "material": MaterialSettings(),
        "pricing": _pricing(),
        "plan": _plan(excluded=True),
        "quantity": 2,
    }
    excluded = estimator.estimate(**common)
    included = estimator.estimate(**common, included_operation_ids=["OP-1"])

    assert excluded["action_items"]
    action = excluded["action_items"][0]
    assert action["action"] == "include_operation"
    assert action["operation_id"] == "OP-1"
    assert action["suggested_inr"] == pytest.approx(200.0)

    operation_line = next(line for line in included["lines"] if line.id == "operation:OP-1")
    assert operation_line.checked is True
    assert operation_line.subtotal == pytest.approx(200.0)
    assert included["batch"]["total"] > excluded["batch"]["total"]
    assert included["action_items"] == []


def test_geometry_warning_requires_unusable_envelope() -> None:
    result = estimator.estimate(
        basis="drawing",
        bbox_size_mm=None,
        material=MaterialSettings(),
        pricing=_pricing(),
        plan=_plan(),
        quantity=1,
    )
    codes = {warning.code for warning in result["warnings"]}
    assert "GEOMETRY_SIZE_UNKNOWN" in codes
    material_line = next(line for line in result["lines"] if line.id == "material")
    assert material_line.subtotal is None


def test_route_persists_live_items_and_override_hash(client) -> None:  # noqa: ANN001
    from app.core.db import session_factory
    from app.domain.models import Estimate, Project, Run

    project_id = "pricing-recalc-project"
    run_id = "pricing-recalc-run"
    old_hash = "old-config-hash"
    with session_factory()() as session:
        session.add(Project(id=project_id, name="Pricing recalc"))
        session.flush()
        session.add(Run(id=run_id, project_id=project_id, status="completed"))
        session.flush()
        session.add(
            Estimate(
                id="pricing-recalc-estimate",
                project_id=project_id,
                run_id=run_id,
                basis="cad",
                config_hash=old_hash,
                currency="INR",
                total=1.0,
                confidence=0.5,
                data={
                    "basis": "cad",
                    "plan": {
                        "finished_bbox": {"size": {"x": 100, "y": 50, "z": 20}},
                        "operations": [
                            {
                                "operation_id": "OP-1",
                                "type": "drilling",
                                "estimated_minutes": 10,
                                "auto_costed": True,
                            }
                        ],
                        "excluded_operations": [],
                    },
                },
            )
        )
        session.commit()

    response = client.post(
        f"/api/v1/projects/{project_id}/estimate",
        json={
            "quantity": 3,
            "overrides": {
                "material": {
                    "name": "Aluminum 6061",
                    "density_kg_m3": 2700,
                    "price_per_kg": 450,
                },
                "envelope": {"x": 120, "y": 60, "z": 30},
            },
        },
    )
    assert response.status_code == 200, response.text
    estimate = response.json()["estimate"]
    assert estimate["config_hash"] != old_hash
    changed = client.post(
        f"/api/v1/projects/{project_id}/estimate",
        json={
            "quantity": 3,
            "overrides": {
                "material": {
                    "name": "Aluminum 6061",
                    "density_kg_m3": 2700,
                    "price_per_kg": 451,
                },
                "envelope": {"x": 120, "y": 60, "z": 30},
            },
        },
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["estimate"]["config_hash"] != estimate["config_hash"]
    assert estimate["itemized"]["Total"] == estimate["batch"]["total"]
    assert estimate["per_unit"]["total"] == pytest.approx(
        estimate["batch"]["total"] / 3,
        abs=0.02,
    )
    assert estimate["action_items"] == []

    with session_factory()() as session:
        saved = session.get(Estimate, estimate["id"])
        assert saved is not None
        assert saved.data["itemized"] == estimate["itemized"]
        assert saved.data["per_unit"] == estimate["per_unit"]
        assert saved.data["batch"] == estimate["batch"]
        assert saved.data["action_items"] == estimate["action_items"]
        assert saved.config_hash == estimate["config_hash"]
        assert saved.data["pricing_overrides"]["material"]["price_per_kg"] == 450


def test_local_request_contract_keeps_legacy_payload_compatible() -> None:
    legacy = EstimateRecalculationRequest(quantity=4, included_line_ids=["material"])
    assert legacy.included_operation_ids is None
    assert legacy.overrides.model_dump(exclude_unset=True) == {}

    live = EstimateRecalculationRequest(
        quantity=4,
        included_line_ids=["material"],
        included_operation_ids=["OP-1"],
        overrides={
            "material": {"name": "Aluminum 6061", "density_kg_m3": 2700, "price_per_kg": 420},
            "envelope": {"x": 100, "y": 50, "z": 20},
            "tolerance": {"linear_mm": 0.1, "angular_deg": 0.5},
        },
    )
    assert live.included_operation_ids == ["OP-1"]
    assert live.overrides.envelope is not None
    assert live.overrides.envelope.x == 100
