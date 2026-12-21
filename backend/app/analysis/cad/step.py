"""STEP import, unit detection, and validity (ported + hardened).

The unit regexes come from the previous ``cad_service.py``; the result is
now typed and never scales silently (``units_source="assumed"`` + warning
instead).
"""

from __future__ import annotations

import re
from pathlib import Path

from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.IFSelect import IFSelect_ReturnStatus
from OCP.STEPControl import STEPControl_Reader
from OCP.TopoDS import TopoDS_Shape

from app.analysis.cad.geometry import OcpUnavailable

_STEP_UNIT_PATTERNS = (
    (re.compile(r"SI_UNIT\s*\(\s*\.MILLI\.\s*,\s*\.METRE\.\s*\)", re.I), "mm", 1.0),
    (re.compile(r"SI_UNIT\s*\(\s*\.CENTI\.\s*,\s*\.METRE\.\s*\)", re.I), "cm", 10.0),
    (re.compile(r"SI_UNIT\s*\(\s*\.METRE\.\s*,\s*\.METRE\.\s*\)", re.I), "m", 1000.0),
    (re.compile(r"CONVERSION_BASED_UNIT\s*\(\s*['\"]INCH['\"]", re.I), "inch", 25.4),
    (re.compile(r"CONVERSION_BASED_UNIT\s*\(\s*['\"]FOOT['\"]", re.I), "foot", 304.8),
)


class StepInvalid(Exception):
    pass


def import_step(file_path: Path) -> TopoDS_Shape:
    """Read a STEP file into a TopoDS shape. Raises :class:`StepInvalid`."""

    try:
        reader = STEPControl_Reader()
    except Exception as exc:  # pragma: no cover - depends on install
        raise OcpUnavailable(f"OCP could not be loaded: {exc}") from exc
    status = reader.ReadFile(str(file_path))
    if status != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise StepInvalid(f"reader returned status {status}")
    reader.TransferRoots()
    shape = reader.OneShape()
    if shape is None or shape.IsNull():
        raise StepInvalid("the file contains no geometry")
    return shape


def detect_units(file_path: Path) -> dict:
    """Inspect STEP unit declarations; never scales silently."""

    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")[:2_000_000]
    except OSError:
        text = ""
    found: list[tuple[str, float]] = []
    for pattern, unit, factor in _STEP_UNIT_PATTERNS:
        if pattern.search(text):
            found.append((unit, factor))
    unique: list[tuple[str, float]] = []
    for item in found:
        if item not in unique:
            unique.append(item)
    if not unique:
        return {
            "source": "unknown",
            "normalized": "mm",
            "conversion_factor": 1.0,
            "confidence": 0.25,
            "ambiguous": False,
            "warning": "No explicit length unit declaration; millimetres assumed.",
        }
    names = {name for name, _ in unique}
    ambiguous = len(names) > 1
    source, factor = unique[0]
    return {
        "source": source,
        "normalized": "mm",
        "conversion_factor": factor,
        "confidence": 0.45 if ambiguous else 0.98,
        "ambiguous": ambiguous,
        "warning": (
            "Multiple length-unit declarations were found; the first was used."
            if ambiguous
            else None
        ),
    }


def is_valid(shape: TopoDS_Shape) -> bool:
    try:
        return bool(BRepCheck_Analyzer(shape).IsValid())
    except Exception:
        return False
