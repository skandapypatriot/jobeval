"""Page image rendering and caching.

Rendered page PNGs are cached on disk keyed by
``(asset_sha, dpi, page_no, rotation)`` under ``DATA_DIR/cache/pages`` and are
generated on demand when a client requests a page image.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

from app.core.settings import Settings, get_settings

MAX_LONG_EDGE_PX = 4096


def render_page_png(
    pdf_path: Path,
    page_no: int,
    dpi: int,
    *,
    rotation: int | None = None,
    settings: Settings | None = None,
) -> tuple[bytes, int, int]:
    """Render one page (1-based) to PNG bytes, capped at MAX_LONG_EDGE_PX."""

    settings = settings or get_settings()
    effective_dpi = dpi
    with pymupdf.open(pdf_path) as document:
        page = document[page_no - 1]
        rect = page.rect
        long_edge_pt = max(rect.width, rect.height) or 1.0
        projected = long_edge_pt * effective_dpi / 72.0
        if projected > MAX_LONG_EDGE_PX:
            effective_dpi = int(MAX_LONG_EDGE_PX * 72.0 / long_edge_pt)
        matrix = pymupdf.Matrix(effective_dpi / 72.0, effective_dpi / 72.0)
        if rotation:
            matrix = pymupdf.Matrix(effective_dpi / 72.0, effective_dpi / 72.0).prerotate(
                -rotation
            )
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        data = pixmap.tobytes("png")
        return data, pixmap.width, pixmap.height


def cache_key(asset_sha256: str, dpi: int, page_no: int, rotation: int) -> Path:
    settings = get_settings()
    return settings.pages_cache_dir / asset_sha256[:16] / str(dpi) / f"{page_no}_{rotation}.png"


def cached_page_image(asset_sha256: str, dpi: int, page_no: int, rotation: int) -> bytes | None:
    path = cache_key(asset_sha256, dpi, page_no, rotation)
    if path.exists():
        return path.read_bytes()
    return None


def store_page_image(
    asset_sha256: str,
    dpi: int,
    page_no: int,
    rotation: int,
    data: bytes,
) -> Path:
    path = cache_key(asset_sha256, dpi, page_no, rotation)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path
