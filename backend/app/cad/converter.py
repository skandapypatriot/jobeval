"""Production CAD-to-GLB conversion pipeline.

STEP and IGES are imported with OCP/OCCT, tessellated to an indexed triangle
mesh, reduced to a bounded face count, and exported as binary glTF.  STL is
kept as a first-class input and is converted from its native triangle mesh.
"""

from __future__ import annotations

import hashlib
import importlib.util
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.cad.glb import validate_glb, write_indexed_glb
from app.cad.importer import (
    CadImportError,
    ImportedCad,
    import_cad,
    source_format_for_path,
)
from app.cad.mesh import load_stl_mesh, mesh_counts, simplify_mesh, tessellate_shape

logger = logging.getLogger(__name__)

CONVERTER_VERSION = "1"


class ConversionError(Exception):
    """A CAD model could not be converted to GLB."""


@dataclass(frozen=True)
class ConversionOptions:
    """Tessellation, reduction, and export controls."""

    mesh_deflection_mm: float = 0.25
    mesh_angle_rad: float = 0.35
    max_triangles: int = 150_000
    compress: bool = True


@dataclass(frozen=True)
class ConversionResult:
    """Metadata about a generated GLB (the bytes remain in the cache file)."""

    path: Path
    source_format: str
    byte_size: int
    sha256: str
    vertex_count: int
    triangle_count: int
    source_triangle_count: int
    simplified: bool
    compressed: bool
    units: dict[str, Any]
    converter_version: str = CONVERTER_VERSION

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["path"] = str(self.path)
        return payload


def convert_to_glb(
    source_path: Path | str,
    output_path: Path | str,
    *,
    source_format: str | None = None,
    options: ConversionOptions | None = None,
    shape: Any | None = None,
    mesh: Any | None = None,
    units: dict[str, Any] | None = None,
) -> ConversionResult:
    """Convert a STEP, IGES, or STL source into a valid binary GLB file."""

    settings = options or ConversionOptions()
    source = Path(source_path)
    target = Path(output_path)
    fmt = (source_format or source_format_for_path(source)).lower()

    try:
        if fmt in {"step", "iges"}:
            imported: ImportedCad | None = None
            if shape is None:
                imported = import_cad(source, fmt)
                shape = imported.shape
            if units is None:
                units = imported.units if imported is not None else _assumed_units()
            if mesh is None:
                factor = max(float(units.get("conversion_factor", 1.0)), 1e-12)
                native_deflection = float(settings.mesh_deflection_mm) / factor
                mesh = tessellate_shape(shape, native_deflection, settings.mesh_angle_rad)
        elif fmt == "stl":
            units = units or _assumed_units()
            if mesh is None:
                mesh = load_stl_mesh(source)
        else:
            raise ConversionError(f"Unsupported CAD format: {fmt}")
    except (CadImportError, ConversionError) as exc:
        raise ConversionError(str(exc)) from exc
    except Exception as exc:
        raise ConversionError(f"CAD conversion failed: {exc}") from exc

    try:
        factor = max(float(units.get("conversion_factor", 1.0)), 1e-12)
        vertices = np.asarray(mesh.vertices, dtype=np.float64) * factor
        faces = np.asarray(mesh.faces, dtype=np.int64)
        if not len(vertices) or not len(faces):
            raise ConversionError("the source model contains no triangles")
        if int(faces.max()) >= len(vertices):
            raise ConversionError("the source mesh contains an invalid face index")

        # Copy the arrays into a mesh in millimetres.  Keeping this mesh
        # indexed is important for both browser upload size and Draco.
        import trimesh

        export_mesh = trimesh.Trimesh(
            vertices=vertices,
            faces=faces,
            process=False,
            validate=True,
        )
        source_triangle_count = len(export_mesh.faces)
        export_mesh, simplified = simplify_mesh(export_mesh, settings.max_triangles)
        vertex_count, triangle_count = mesh_counts(export_mesh)

        data, compressed = _export_glb(export_mesh, compress=settings.compress)
        validate_glb(data)
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError(f"CAD mesh export failed: {exc}") from exc

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return ConversionResult(
        path=target,
        source_format=fmt,
        byte_size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        vertex_count=vertex_count,
        triangle_count=triangle_count,
        source_triangle_count=source_triangle_count,
        simplified=simplified,
        compressed=compressed,
        units=dict(units),
    )


def _export_glb(mesh: Any, *, compress: bool) -> tuple[bytes, bool]:
    """Prefer trimesh's GLB exporter, falling back to the local writer."""

    try:
        import trimesh
        from trimesh.exchange.gltf import export_glb as trimesh_export_glb

        scene = trimesh.Scene(mesh)
        draco_available = importlib.util.find_spec("DracoPy") is not None
        use_draco = bool(compress and draco_available)
        data = trimesh_export_glb(
            scene,
            include_normals=True,
            unitize_normals=True,
            extension_draco=use_draco,
        )
        if isinstance(data, bytes):
            return data, use_draco
    except Exception as exc:
        logger.warning("trimesh GLB export failed; using deterministic fallback: %s", exc)

    vertices = np.asarray(mesh.vertices, dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.uint32)
    return write_indexed_glb(vertices, faces), False


def _assumed_units() -> dict[str, Any]:
    return {
        "source": "unknown",
        "normalized": "mm",
        "conversion_factor": 1.0,
        "confidence": 0.25,
        "ambiguous": False,
        "warning": "STL does not declare units; millimetres assumed.",
        "source_type": "stl",
    }
