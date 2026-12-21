"""Deterministic fake VLM used by the test suite and offline demos.

Enabled with ``FAKE_VLM=1`` (or an explicit ``fake=True`` client). Returns a
plausible page result derived from the image hash so responses are stable and
every consumer of the pipeline (merge, confidence, workspace) is exercised.
"""

from __future__ import annotations

import hashlib

from app.analysis.drawing.schema import VlmPageResult


def _stable_floats(seed: str, count: int, low: float, high: float) -> list[float]:
    digest = hashlib.sha256(seed.encode()).digest()
    span = high - low
    return [low + (digest[i % len(digest)] / 255.0) * span for i in range(count)]


def fake_page_result(image_png: bytes, page_no: int, page_count: int) -> VlmPageResult:
    """Build a deterministic page result from the image bytes."""

    image_hash = hashlib.sha256(image_png).hexdigest()[:12]
    seed = f"{image_hash}:{page_no}"
    dims = _stable_floats(f"dim:{seed}", 6, 2.0, 120.0)
    return VlmPageResult.model_validate(
        {
            "units_detected": "mm",
            "units_confidence": 0.9,
            "page_confidence": 0.82,
            "title_block": {
                "part_number": f"FAKE-PN-{image_hash[:6].upper()}",
                "revision": "A",
                "material": "AL 6061-T6",
                "finish": "Anodize",
                "title": "Fake bracket",
                "scale": "1:1",
                "sheet": f"{page_no}/{page_count}",
                "company": "Fake Industries",
                "tolerance": "±0.1 mm",
                "quantity": 1,
            },
            "material_specification": {
                "name": "Aluminum 6061",
                "spec": "AL 6061-T6",
                "standard": "ASTM B221",
            },
            "general_tolerance": {"linear": 0.1, "angular": 0.5, "unit": "mm"},
            "dimensions": [
                {
                    "id": f"D-{page_no}-{index + 1}",
                    "kind": kind,
                    "value": value,
                    "unit": "mm",
                    "tolerance": {"upper": 0.1, "lower": -0.1},
                    "raw_text": f"{prefix}{value:.1f} ±0.1",
                    "bbox": _bbox_for(page_no, index),
                    "feature_hint": "hole" if kind == "diameter" else None,
                    "confidence": 0.9,
                }
                for index, (kind, value, prefix) in enumerate(
                    zip(
                        ("diameter", "linear", "radius", "linear", "depth", "chamfer"),
                        dims,
                        ("⌀", "", "R", "", "↧", "CHAMFER "),
                        strict=True,
                    )
                )
            ],
            "hole_groups": [
                {
                    "id": f"H-{page_no}-1",
                    "quantity": 6,
                    "diameter": 5.1,
                    "diameter_unit": "mm",
                    "through": True,
                    "raw_text": "6X Ø5.1 THRU",
                    "bbox": _bbox_for(page_no, 10),
                    "confidence": 0.9,
                    "evidence": {"source": "fake", "raw_text": "6X Ø5.1 THRU"},
                }
            ],
            "notes": [
                {
                    "id": f"N-{page_no}-1",
                    "category": "material",
                    "text": "MATERIAL: AL 6061-T6",
                    "bbox": [0.02, 0.9, 0.3, 0.94],
                    "confidence": 0.9,
                }
            ],
            "gdt": [
                {
                    "id": f"G-{page_no}-1",
                    "kind": "position",
                    "value": 0.2,
                    "unit": "mm",
                    "datums": ["A", "B"],
                    "raw_text": "⌖ ⌀0.2 A B",
                    "bbox": [0.5, 0.2, 0.6, 0.3],
                    "confidence": 0.85,
                }
            ],
            "warnings": [],
        }
    )


def _bbox_for(page_no: int, index: int) -> list[float]:
    values = _stable_floats(f"bbox:{page_no}:{index}", 4, 0.05, 0.85)
    x0, y0 = values[0], values[1]
    return [x0, y0, min(1.0, x0 + 0.08), min(1.0, y0 + 0.04)]
