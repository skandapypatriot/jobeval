"""PyMuPDF text/vector extraction with span merging and bbox normalization.

Bboxes are normalized once, here, at the boundary: ``[x0, y0, x1, y1]`` in
0..1, origin top-left, page rotation applied. Invalid boxes are dropped.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import pymupdf

logger = logging.getLogger(__name__)


@dataclass
class Span:
    text: str
    bbox: tuple[float, float, float, float] | None  # normalized
    font: str | None = None
    size: float | None = None


@dataclass
class TextLayer:
    page_no: int
    width_pt: float
    height_pt: float
    rotation: int
    text_chars: int = 0
    vector_paths: int = 0
    image_coverage: float = 0.0
    spans: list[Span] = field(default_factory=list)
    invalid_bboxes: int = 0


def _normalize_bbox(
    rect: pymupdf.Rect, raw: tuple[float, float, float, float], rotation: int
) -> tuple[float, float, float, float] | None:
    """Map a PDF-point bbox to normalized top-left coordinates with rotation."""

    x0, y0, x1, y1 = raw
    if x1 <= x0 or y1 <= y0:
        return None
    page_w = rect.width or 1.0
    page_h = rect.height or 1.0
    points = [(x0, y0), (x1, y1)]
    rotated: list[tuple[float, float]] = []
    for x, y in points:
        if rotation == 90:
            rx, ry = y, page_h - x
        elif rotation == 180:
            rx, ry = page_w - x, page_h - y
        elif rotation == 270:
            rx, ry = page_w - y, x
        else:
            rx, ry = x, y
        rotated.append((rx, ry))
    (ax, ay), (bx, by) = rotated
    nx0, ny0 = min(ax, bx), min(ay, by)
    nx1, ny1 = max(ax, bx), max(ay, by)
    return (
        max(0.0, min(1.0, nx0 / page_w)),
        max(0.0, min(1.0, ny0 / page_h)),
        max(0.0, min(1.0, nx1 / page_w)),
        max(0.0, min(1.0, ny1 / page_h)),
    )


def _merge_line_spans(raw_spans: list[Span]) -> list[Span]:
    """Union adjacent spans on the same line so split text merges.

    ``⌀ 8 ± 0.1`` frequently arrives as three spans; the merged bbox and text
    make the dimension regex much more reliable.
    """

    if len(raw_spans) <= 1:
        return raw_spans
    merged: list[Span] = []
    gap_join = 0.008  # normalized gap under which spans are joined
    for span in raw_spans:
        if (
            merged
            and merged[-1].bbox
            and span.bbox
            and _same_line(merged[-1].bbox, span.bbox)
            and span.bbox[0] - merged[-1].bbox[2] <= gap_join
        ):
            previous = merged[-1]
            joined_text = _join_text(previous.text, span.text)
            box = (
                previous.bbox[0],
                min(previous.bbox[1], span.bbox[1]),
                span.bbox[2],
                max(previous.bbox[3], span.bbox[3]),
            )
            merged[-1] = Span(
                text=joined_text,
                bbox=box,
                font=previous.font,
                size=max(previous.size or 0.0, span.size or 0.0) or None,
            )
        else:
            merged.append(span)
    return merged


def _same_line(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    a_mid = (a[1] + a[3]) / 2
    b_mid = (b[1] + b[3]) / 2
    tolerance = max((a[3] - a[1]), (b[3] - b[1])) * 0.6 + 0.002
    return abs(a_mid - b_mid) <= tolerance


def _join_text(left: str, right: str) -> str:
    if not left:
        return right
    if not right:
        return left
    if left.endswith(" ") or right.startswith(" "):
        return left + right
    return f"{left} {right}" if _needs_space(left[-1], right[0]) else left + right


def _needs_space(left_char: str, right_char: str) -> bool:
    symbols = "⌀Ø↧°±x×R.M,"
    return not (
        (left_char.isdigit() and right_char.isdigit())
        or left_char in symbols
        or right_char in symbols
    )


def extract_text_layer(page: pymupdf.Page, page_no: int) -> TextLayer:
    """Extract merged spans and page metrics for one page."""

    rect = page.rect
    rotation = page.rotation or 0
    layer = TextLayer(
        page_no=page_no,
        width_pt=round(rect.width, 2),
        height_pt=round(rect.height, 2),
        rotation=rotation,
    )

    info = page.get_text("dict")
    raw_spans: list[Span] = []
    char_count = 0
    for block in info.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = str(span.get("text", "")).strip()
                if not text:
                    continue
                char_count += len("".join(text.split()))
                bbox = _normalize_bbox(rect, span["bbox"], rotation)
                if bbox is None:
                    layer.invalid_bboxes += 1
                    logger.debug("BBOX_INVALID dropped span %r", text[:40])
                    continue
                raw_spans.append(
                    Span(text=text, bbox=bbox, font=span.get("font"), size=span.get("size"))
                )
    layer.text_chars = char_count
    layer.spans = _merge_line_spans(raw_spans)

    try:
        drawings = page.get_drawings()
        layer.vector_paths = len(drawings)
    except Exception:  # pragma: no cover - defensive for odd pages
        layer.vector_paths = 0

    page_area = rect.get_area() or 1.0
    image_area = 0.0
    for image in page.get_image_info():
        bbox = image.get("bbox")
        if not bbox:
            continue
        image_area += max(0.0, (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]))
    layer.image_coverage = min(1.0, image_area / page_area)
    return layer


def classify_page(layer: TextLayer) -> str:
    """Classify a page per §7.1 of the plan."""

    if layer.text_chars < 5 and layer.vector_paths < 3 and layer.image_coverage < 0.01:
        return "blank"
    if layer.text_chars < 20 and layer.image_coverage > 0.5:
        return "scanned"
    if layer.text_chars > 4000 and layer.vector_paths < 10:
        return "text_dense"
    return "drawing"
