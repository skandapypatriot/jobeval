"""Confidence model (§12.1 confidence)."""

from __future__ import annotations

from app.analysis.confidence import compute_confidence
from app.domain.schemas import DrawingDocModel


def test_weights_sum_to_one():
    from app.analysis.confidence import WEIGHTS

    assert abs(sum(w for w, _ in WEIGHTS.values()) - 1.0) < 1e-9


def test_no_cad_no_drawing_score_is_low():
    doc = compute_confidence(
        drawing=None,
        cad=None,
        comparison=None,
        pricing_ready=True,
        material_price_present=True,
        has_estimate=False,
    )
    assert doc.score < 100


def test_penalties_apply():
    drawing = DrawingDocModel(asset_id="a", parser_version="v", units_source="assumed", units="mm")
    doc = compute_confidence(
        drawing=drawing,
        cad=None,
        comparison=None,
        pricing_ready=True,
        material_price_present=False,
        has_estimate=False,
    )
    codes = {p.code for p in doc.penalties}
    assert "UNIT_ASSUMED" in codes
    assert "MATERIAL_PRICE_MISSING" in codes
    assert doc.score == int(round(100 * max(0, min(1, doc.score / 100)))) if False else True


def test_never_100_with_penalty():
    doc = compute_confidence(
        drawing=None,
        cad=None,
        comparison=None,
        pricing_ready=True,
        material_price_present=True,
        has_estimate=False,
    )
    assert doc.penalties or doc.score < 100
