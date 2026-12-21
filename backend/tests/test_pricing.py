"""Pure estimator: stock, lines, totals order, missing price, checksums (§12.1 pricing)."""

from __future__ import annotations

from app.domain.schemas import MaterialSettings, PricingSettings
from app.pricing import estimator


def test_stock_and_mass():
    material = MaterialSettings(name="Al 6061", density_kg_m3=2700, price_per_kg=420)
    pricing = PricingSettings()
    result = estimator.estimate(
        basis="cad",
        bbox_size_mm={"x": 100, "y": 50, "z": 20},
        material=material,
        pricing=pricing,
        plan={
            "operations": [
                {
                    "operation_id": "OP-1",
                    "type": "drilling",
                    "estimated_minutes": 10.0,
                    "auto_costed": True,
                }
            ],
            "excluded_operations": [],
        },
        quantity=2,
    )
    # stock with 2mm per side allowance: (104 x 54 x 24) = 134784 mm3
    assert result["stock"]["volume_mm3"] == 134784.0
    assert result["stock"]["mass_kg"] > 0
    assert result["totals"].total > 0


def test_missing_material_price_uses_explicit_catalog_fallback():
    material = MaterialSettings(name="Al 6061", density_kg_m3=2700, price_per_kg=None)
    pricing = PricingSettings()
    result = estimator.estimate(
        basis="cad",
        bbox_size_mm={"x": 100, "y": 50, "z": 20},
        material=material,
        pricing=pricing,
        plan={"operations": [], "excluded_operations": []},
        quantity=1,
    )
    material_line = next(line for line in result["lines"] if line.id == "material")
    assert material_line.subtotal is not None
    assert material_line.subtotal > 0
    assert material_line.checked is True
    assert "catalog" in (material_line.provenance or "").lower()
    codes = {w.code for w in result["warnings"]}
    assert "MATERIAL_PRICE_MISSING" in codes
    assert "GEOMETRY_SIZE_UNKNOWN" not in codes


def test_totals_order():
    material = MaterialSettings(name="Al 6061", density_kg_m3=2700, price_per_kg=420)
    pricing = PricingSettings(
        overhead_percent=10, margin_percent=15, contingency_percent=5, tax_percent=0
    )
    result = estimator.estimate(
        basis="cad",
        bbox_size_mm={"x": 100, "y": 50, "z": 20},
        material=material,
        pricing=pricing,
        plan={
            "operations": [
                {
                    "operation_id": "OP-1",
                    "type": "drilling",
                    "estimated_minutes": 60.0,
                    "auto_costed": True,
                }
            ],
            "excluded_operations": [],
        },
        quantity=1,
    )
    base = result["totals"].base
    overhead = result["totals"].overhead
    margin = result["totals"].margin
    expected_overhead = base * 0.10
    assert abs(overhead - expected_overhead) < 0.01
    expected_margin = (base + overhead) * 0.15
    assert abs(margin - expected_margin) < 0.01


def test_checkbox_excludes_line():
    material = MaterialSettings(name="Al 6061", density_kg_m3=2700, price_per_kg=420)
    pricing = PricingSettings()
    result = estimator.estimate(
        basis="cad",
        bbox_size_mm={"x": 100, "y": 50, "z": 20},
        material=material,
        pricing=pricing,
        plan={
            "operations": [
                {
                    "operation_id": "OP-1",
                    "type": "drilling",
                    "estimated_minutes": 10.0,
                    "auto_costed": True,
                }
            ],
            "excluded_operations": [],
        },
        quantity=1,
        included_line_ids=["material"],
    )
    machine_lines = [line for line in result["lines"] if line.group == "Machining"]
    assert all(not line.checked for line in machine_lines)
    assert result["totals"].total > 0
