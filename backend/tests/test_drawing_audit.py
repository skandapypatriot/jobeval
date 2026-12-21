"""Precision drawing audit regressions (VLM schema, normalization, calibration)."""

from __future__ import annotations

import pymupdf

from app.analysis.confidence import calibrate_component_confidence, compute_confidence
from app.analysis.drawing.normalize import (
    extract_ordinate_envelope,
    parse_filename_quantity,
    parse_grouped_hole_callout,
    reconcile_quantities,
)
from app.analysis.drawing.pipeline import analyze_drawing
from app.analysis.manufacturing import plan
from app.domain.enums import VlmPolicy
from app.domain.schemas import (
    AiSettings,
    DrawingDocModel,
    Feature,
    PageDoc,
)


def test_grouped_hole_and_countersink_callout_is_preserved() -> None:
    callout = parse_grouped_hole_callout(
        "5X Ø.201 THRU ⌵ 0.385 X 82°",
        bbox=(0.1, 0.2, 0.3, 0.25),
    )

    assert callout is not None
    assert callout["quantity"] == 5
    assert callout["diameter"] == 0.201
    assert callout["through"] is True
    assert callout["countersink_major_diameter"] == 0.385
    assert callout["countersink_angle"] == 82.0
    assert callout["raw_text"].startswith("5X")
    assert callout["bbox"] == [0.1, 0.2, 0.3, 0.25]
    assert callout["evidence"]["features"] == ["through", "countersink"]


def test_ordinate_envelope_uses_axis_coordinates_not_largest_dimensions() -> None:
    envelope = extract_ordinate_envelope(
        [
            {
                "kind": "ordinate",
                "axis": "x",
                "value": 0,
                "is_datum": True,
                "raw_text": "0",
                "confidence": 0.95,
            },
            {
                "kind": "ordinate",
                "axis": "x",
                "value": 100,
                "raw_text": "100",
                "confidence": 0.9,
            },
            {
                "kind": "ordinate",
                "axis": "y",
                "value": 80,
                "raw_text": "80",
                "confidence": 0.9,
            },
            {
                "kind": "linear",
                "value": 999,
                "raw_text": "999 unrelated",
                "confidence": 0.99,
            },
        ],
        unit="mm",
    )

    assert envelope is not None
    assert envelope["datum"]["value"] == 0.0
    assert envelope["max_coordinates"] == {"x": 100.0, "y": 80.0}
    assert envelope["overall_size"] == {"x": 100.0, "y": 80.0}
    assert "z" not in envelope["max_coordinates"]


def test_filename_and_bom_quantity_conflict_retains_both_values() -> None:
    assert parse_filename_quantity("bracket-Qnt4-QTY.pdf") == 4
    conflict = reconcile_quantities(
        4,
        1,
        filename_evidence={"source": "filename", "raw_text": "Qnt4", "confidence": 0.95},
        bom_evidence={"source": "bom_title_block", "raw_text": "QTY: 1", "confidence": 0.8},
    )

    assert conflict is not None
    assert conflict["filename_quantity"] == 4
    assert conflict["bom_quantity"] == 1
    assert conflict["selected_quantity"] == 4
    assert conflict["resolution"] == "filename_quantity_tag_preferred"
    assert 0 <= conflict["confidence"] <= 1
    assert "both values" in conflict["message"].lower()
    assert {source["value"] for source in conflict["sources"]} == {4, 1}


def test_pipeline_uses_original_filename_for_quantity_conflict(tmp_path) -> None:
    pdf_path = tmp_path / "source.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "QTY: 1")
    page.insert_text((72, 100), "6X DIA.201 THRU")
    document.save(pdf_path)
    document.close()

    result = analyze_drawing(
        pdf_path=pdf_path,
        asset_id="drawing-asset",
        sha256="sha",
        ai=AiSettings(),
        vlm_policy=VlmPolicy.OFF,
        original_filename="bracket-Qnt4.pdf",
    )

    assert result.doc.filename_quantity == 4
    assert result.doc.bom_quantity == 1
    assert result.doc.qty_conflict is not None
    assert result.doc.qty_conflict["selected_quantity"] == 4
    assert result.doc.pages[0].hole_groups[0].quantity == 6


def test_confidence_floor_reserves_sub_half_for_severe_extraction_failures() -> None:
    assert calibrate_component_confidence(0.2) == 0.5

    ordinary = DrawingDocModel(
        asset_id="drawing",
        parser_version="v3",
        units="mm",
        units_source="assumed",
        confidence=0.55,
        qty_conflict={
            "filename_quantity": 4,
            "bom_quantity": 1,
            "selected_quantity": 4,
            "resolution": "filename_quantity_tag_preferred",
            "confidence": 0.8,
            "message": "Quantity sources conflict.",
            "sources": [],
        },
    )
    confidence = compute_confidence(
        drawing=ordinary,
        cad=None,
        comparison=None,
        pricing_ready=True,
        material_price_present=True,
        has_estimate=True,
    )
    assert confidence.score >= 50
    assert "QUANTITY_CONFLICT" in {penalty.code for penalty in confidence.penalties}

    failed = DrawingDocModel(
        asset_id="scan",
        parser_version="v3",
        units="mm",
        units_source="drawing",
        confidence=0.2,
        pages=[
            PageDoc(
                page_no=1,
                classification="scanned",
                vlm_status="unavailable",
                confidence=0.2,
            )
        ],
    )
    failed_confidence = compute_confidence(
        drawing=failed,
        cad=None,
        comparison=None,
        pricing_ready=True,
        material_price_present=True,
        has_estimate=True,
    )
    assert failed_confidence.score < 50


def test_low_confidence_operation_is_an_actionable_review_item() -> None:
    result = plan(
        [Feature(id="F-1", type="through_hole", confidence=0.4)],
        None,
        min_confidence=0.5,
    )

    assert result["action_items"]
    action = result["action_items"][0]
    assert action["operation_id"]
    assert action["action"] == "include_operation"
    assert action["confidence"] == 0.4
    assert action["suggested_price_inr"] > 0
    assert action["pricing_basis"]["currency"] == "INR"
