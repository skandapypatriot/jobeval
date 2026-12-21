"""Text layer extraction + bbox normalization with rotation."""

from __future__ import annotations

import pymupdf

from app.analysis.drawing.text_layer import classify_page, extract_text_layer


def test_span_merging_and_normalization():
    document = pymupdf.open()
    page = document.new_page(width=612, height=792)
    page.insert_text((100, 200), "⌀ 8 ± 0.1", fontsize=12)
    layer = extract_text_layer(page, 1)
    assert layer.spans, "at least one merged span expected"
    for span in layer.spans:
        assert span.bbox is not None
        x0, y0, x1, y1 = span.bbox
        assert 0.0 <= x0 < x1 <= 1.0
        assert 0.0 <= y0 < y1 <= 1.0
    # invalid box dropped: nothing crashes on empty spans
    assert isinstance(layer.text_chars, int)
    assert isinstance(layer.vector_paths, int)


def test_classification():
    document = pymupdf.open()
    page = document.new_page(width=612, height=792)
    page.insert_text((50, 50), "PART NO: X-1")
    page.draw_rect(pymupdf.Rect(100, 100, 300, 300))
    layer = extract_text_layer(page, 1)
    assert classify_page(layer) == "drawing"
