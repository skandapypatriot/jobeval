"""Normalized geometry metadata helpers used as a CAD-analysis fallback."""

from __future__ import annotations

import math
from typing import Any


def metrics_from_mesh(mesh: Any, conversion_factor: float = 1.0) -> dict[str, Any]:
    """Return the shared geometry contract for a trimesh mesh.

    Vertices are expected to be in the source unit.  ``conversion_factor`` is
    the number of millimetres in one source unit.
    """

    factor = float(conversion_factor)
    vertices = mesh.vertices
    faces = mesh.faces
    if len(vertices) == 0 or len(faces) == 0:
        raise ValueError("the mesh contains no geometry")

    minimum = vertices.min(axis=0) * factor
    maximum = vertices.max(axis=0) * factor
    size = maximum - minimum
    try:
        is_watertight = bool(mesh.is_watertight)
    except Exception:
        is_watertight = False
    try:
        if is_watertight and abs(float(mesh.volume)) > 1e-12:
            centre = mesh.center_mass * factor
        else:
            centre = mesh.bounding_box.centroid * factor
    except Exception:
        centre = mesh.bounding_box.centroid * factor

    volume_mm3 = abs(float(mesh.volume)) * factor**3 if is_watertight else 0.0
    area_mm2 = abs(float(mesh.area)) * factor**2
    bbox_mm = {
        "min": {"x": float(minimum[0]), "y": float(minimum[1]), "z": float(minimum[2])},
        "max": {"x": float(maximum[0]), "y": float(maximum[1]), "z": float(maximum[2])},
        "size": {"x": float(size[0]), "y": float(size[1]), "z": float(size[2])},
    }
    bbox_in = {
        "min": {key: value / 25.4 for key, value in bbox_mm["min"].items()},
        "max": {key: value / 25.4 for key, value in bbox_mm["max"].items()},
        "size": {key: value / 25.4 for key, value in bbox_mm["size"].items()},
    }
    return {
        "bbox_mm": bbox_mm,
        "bbox_in": bbox_in,
        "volume_cm3": volume_mm3 / 1000.0,
        "surface_area_cm2": area_mm2 / 100.0,
        "center_of_mass_mm": {
            "x": float(centre[0]),
            "y": float(centre[1]),
            "z": float(centre[2]),
        },
        "source_type": "mesh",
    }


def metrics_from_brep(shape: Any, conversion_factor: float = 1.0) -> dict[str, Any]:
    """Return the shared geometry contract for an OCCT B-rep shape."""

    from app.analysis.cad.geometry import bbox_of, centroid_of, surface_area_of, volume_of

    factor = float(conversion_factor)
    low, high = bbox_of(shape)
    minimum = {key: value * factor for key, value in low.items()}
    maximum = {key: value * factor for key, value in high.items()}
    size = {key: maximum[key] - minimum[key] for key in ("x", "y", "z")}
    centre = centroid_of(shape)
    centre_mm = {key: value * factor for key, value in centre.items()}
    bbox_mm = {"min": minimum, "max": maximum, "size": size}
    bbox_in = {
        group: {key: value / 25.4 for key, value in values.items()}
        for group, values in bbox_mm.items()
    }
    volume_mm3 = abs(volume_of(shape)) * factor**3
    area_mm2 = abs(surface_area_of(shape)) * factor**2
    if not math.isfinite(volume_mm3) or not math.isfinite(area_mm2):
        raise ValueError("the B-rep geometry properties are not finite")
    return {
        "bbox_mm": bbox_mm,
        "bbox_in": bbox_in,
        "volume_cm3": volume_mm3 / 1000.0,
        "surface_area_cm2": area_mm2 / 100.0,
        "center_of_mass_mm": centre_mm,
        "source_type": "brep",
    }
