"""DXF extraction (§12.1 dxf)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from app.analysis.drawing import dxf as dxf_module
from tests.fixtures import make_dxf


def test_dxf_units_and_text():
    path = Path(tempfile.mkdtemp()) / "part.dxf"
    make_dxf(path)
    doc = dxf_module.parse_dxf(path.read_bytes(), "asset-1")
    assert doc.units == "mm"
    assert len(doc.pages) == 1
    assert doc.pages[0].status in {"ok", "partial"}
    texts = [n.text for n in doc.pages[0].notes]
    assert any("BRACKET" in t for t in texts) or any("MATERIAL" in t for t in texts)
