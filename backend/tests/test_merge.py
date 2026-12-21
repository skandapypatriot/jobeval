"""Merge dedupe/provenance (§12.1 merge)."""

from __future__ import annotations

from app.analysis.drawing.merge import build_page_doc
from app.analysis.drawing.normalize import ExtractedValue
from app.analysis.drawing.schema import (
    VlmDimension,
    VlmPageResult,
)


def test_duplicate_merge_and_provenance():
    vlm = VlmPageResult(
        units_detected="mm",
        dimensions=[
            VlmDimension(
                id="D-1-0001",
                kind="diameter",
                value=8.0,
                unit="mm",
                raw_text="⌀8",
                bbox=[0.4, 0.5, 0.45, 0.55],
                confidence=0.9,
            )
        ],
    )
    page = build_page_doc(
        __import__("app.analysis.drawing.merge", fromlist=["PageInputs"]).PageInputs(
            page_no=1,
            text_values=[
                ExtractedValue(
                    "diameter",
                    8.0,
                    "⌀8 ±0.1",
                    (0.41, 0.52, 0.47, 0.56),
                    tolerance=(0.1, -0.1),
                    confidence=0.75,
                )
            ],
            text_notes=[],
            text_gdt=[],
            text_spans=[],
            vlm=vlm,
            classification="drawing",
        )
    )
    dims = page.dimensions
    assert len(dims) == 1
    assert "text" in dims[0].sources and "vlm" in dims[0].sources
    assert dims[0].bbox == (0.41, 0.52, 0.47, 0.56)  # text bbox preferred
    assert dims[0].tolerance is not None


def test_conflicting_values_kept():
    vlm = VlmPageResult(
        units_detected="mm",
        dimensions=[
            VlmDimension(
                id="D-1-0001",
                kind="diameter",
                value=10.0,
                unit="mm",
                raw_text="⌀10",
                bbox=[0.4, 0.5, 0.45, 0.55],
                confidence=0.8,
            )
        ],
    )
    from app.analysis.drawing.merge import PageInputs

    page = build_page_doc(
        PageInputs(
            page_no=1,
            text_values=[
                ExtractedValue("diameter", 8.0, "⌀8", (0.41, 0.52, 0.47, 0.56), None, 0.75)
            ],
            text_notes=[],
            text_gdt=[],
            text_spans=[],
            vlm=vlm,
            classification="drawing",
        )
    )
    groups = {d.conflict_group for d in page.dimensions if d.conflict_group}
    assert len(page.dimensions) == 2  # both kept
    assert groups, "conflict groups recorded"
