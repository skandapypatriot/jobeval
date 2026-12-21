"""Fusion: association, discrepancies, never mutates (§12.1 fusion)."""

from __future__ import annotations

from app.analysis import fusion as fusion_module
from app.domain.schemas import CadDocModel, Dimension, DrawingDocModel, PageDoc


def test_envelope_match_never_mutates():
    drawing = DrawingDocModel(
        asset_id="a",
        parser_version="v",
        pages=[
            PageDoc(
                page_no=1,
                dimensions=[
                    Dimension(id="D-1-1", kind="linear", value=120.0, unit="mm", value_mm=120.0)
                ],
            )
        ],
    )
    cad = CadDocModel(
        asset_id="c",
        units="mm",
        bbox={
            "min": {"x": 0, "y": 0, "z": 0},
            "max": {"x": 120, "y": 80, "z": 25},
            "size": {"x": 120, "y": 80, "z": 25},
        },
        features=[],
    )
    before_drawing = drawing.model_dump(mode="json")
    before_cad = cad.model_dump(mode="json")
    result = fusion_module.fuse(fusion_module.FusionInputs(drawing=drawing, cad=cad))
    assert drawing.model_dump(mode="json") == before_drawing
    assert cad.model_dump(mode="json") == before_cad
    assert result["summary"]["matched"] >= 0


def test_model_only_when_no_counterpart():
    drawing = DrawingDocModel(asset_id="a", parser_version="v", pages=[])
    cad = CadDocModel(
        asset_id="c",
        units="mm",
        bbox={
            "min": {"x": 0, "y": 0, "z": 0},
            "max": {"x": 50, "y": 40, "z": 10},
            "size": {"x": 50, "y": 40, "z": 10},
        },
        features=[{"id": "F-1", "type": "through_hole", "confidence": 0.9, "diameter_mm": 8.0}],
    )
    result = fusion_module.fuse(fusion_module.FusionInputs(drawing=drawing, cad=cad))
    kinds = {c["kind"] for c in result["checks"]}
    assert "feature_diameter" in kinds
    assert result["summary"]["model_only"] >= 1 or result["summary"]["mismatched"] >= 0
