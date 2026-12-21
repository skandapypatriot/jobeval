"""OCP/OCCT import boundary for STEP and IGES solid models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from OCP.IFSelect import IFSelect_ReturnStatus
from OCP.IGESControl import IGESControl_Reader
from OCP.STEPControl import STEPControl_Reader
from OCP.TopoDS import TopoDS_Shape


class CadImportError(Exception):
    """The source CAD file could not be imported."""


class UnsupportedCadFormat(CadImportError):
    """The source extension is not a supported CAD format."""


@dataclass(frozen=True)
class ImportedCad:
    """An imported B-rep and its normalized unit declaration."""

    shape: TopoDS_Shape
    source_format: str
    units: dict[str, Any]


def source_format_for_path(path: Path | str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in {".step", ".stp"}:
        return "step"
    if suffix in {".iges", ".igs"}:
        return "iges"
    if suffix == ".stl":
        return "stl"
    raise UnsupportedCadFormat(f"Unsupported CAD extension: {suffix or '<none>'}")


def import_cad(path: Path | str, source_format: str | None = None) -> ImportedCad:
    """Import a STEP or IGES file into an OCCT ``TopoDS_Shape``."""

    source_path = Path(path)
    fmt = (source_format or source_format_for_path(source_path)).lower()
    if fmt == "step":
        return _import_step(source_path)
    if fmt == "iges":
        return _import_iges(source_path)
    raise UnsupportedCadFormat(f"Unsupported B-rep CAD format: {fmt}")


def _import_step(path: Path) -> ImportedCad:
    from app.analysis.cad.step import detect_units

    try:
        reader = STEPControl_Reader()
        status = reader.ReadFile(str(path))
        if status != IFSelect_ReturnStatus.IFSelect_RetDone:
            raise CadImportError(f"STEP reader returned status {status}")
        reader.TransferRoots()
        shape = reader.OneShape()
    except CadImportError:
        raise
    except Exception as exc:
        raise CadImportError(f"STEP import failed: {exc}") from exc
    if shape is None or shape.IsNull():
        raise CadImportError("the STEP file contains no geometry")

    units = detect_units(path)
    units["source_type"] = "step"
    return ImportedCad(shape=shape, source_format="step", units=units)


def _import_iges(path: Path) -> ImportedCad:
    try:
        reader = IGESControl_Reader()
        status = reader.ReadFile(str(path))
        if status != IFSelect_ReturnStatus.IFSelect_RetDone:
            raise CadImportError(f"IGES reader returned status {status}")
        units = _detect_iges_units(reader)
        reader.TransferRoots()
        shape = reader.OneShape()
    except CadImportError:
        raise
    except Exception as exc:
        raise CadImportError(f"IGES import failed: {exc}") from exc
    if shape is None or shape.IsNull():
        raise CadImportError("the IGES file contains no geometry")

    units["source_type"] = "iges"
    return ImportedCad(shape=shape, source_format="iges", units=units)


def _detect_iges_units(reader: IGESControl_Reader) -> dict[str, Any]:
    """Read the IGES global unit declaration and normalize it to millimetres."""

    try:
        section = reader.IGESModel().GlobalSection()
        raw_name = section.UnitName().ToCString().strip()
        unit_value = float(section.UnitValue())
    except Exception:
        return _assumed_units("IGES unit declaration could not be read", "iges_header")

    normalized_name = raw_name.strip().upper().replace(" ", "")
    known = {
        "INCH": ("inch", 25.4),
        "INCHES": ("inch", 25.4),
        "FT": ("foot", 304.8),
        "FEET": ("foot", 304.8),
        "MM": ("mm", 1.0),
        "MILLIMETER": ("mm", 1.0),
        "MILLIMETRE": ("mm", 1.0),
        "CM": ("cm", 10.0),
        "CENTIMETER": ("cm", 10.0),
        "CENTIMETRE": ("cm", 10.0),
        "M": ("m", 1000.0),
        "METRE": ("m", 1000.0),
        "METER": ("m", 1000.0),
    }
    if normalized_name in known:
        source, factor = known[normalized_name]
    elif unit_value > 0:
        # OCCT's IGESData_GlobalSection::UnitValue is expressed in mm.
        source = raw_name.lower() or "iges"
        factor = unit_value
    else:
        return _assumed_units(
            "The IGES unit declaration is invalid; millimetres assumed.", "iges_header"
        )

    return {
        "source": source,
        "normalized": "mm",
        "conversion_factor": factor,
        "confidence": 0.98,
        "ambiguous": False,
        "warning": None,
    }


def _assumed_units(message: str, source: str) -> dict[str, Any]:
    return {
        "source": "unknown",
        "normalized": "mm",
        "conversion_factor": 1.0,
        "confidence": 0.25,
        "ambiguous": False,
        "warning": message,
        "source_type": source,
    }
