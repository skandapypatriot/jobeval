"""Geometry utilities over OCP shapes.

The helpers in this module deliberately return plain Python values so they can be
placed directly in the JSON metadata emitted by the CAD pipeline.  OCP is an
optional runtime dependency at import time: importing this module succeeds even
when OCP is not installed, while calls which need OCP raise
:class:`OcpUnavailable` with an actionable message.
"""

from __future__ import annotations

import math
from typing import Any


class GeometryError(Exception):
    """Base class for geometry operations which cannot produce a result."""


class InvalidGeometry(GeometryError, ValueError):
    """The supplied shape or bounding box is not valid for measurement."""


class OcpUnavailable(GeometryError):
    """OCP (the OCCT Python binding) could not be loaded."""


_OCP_IMPORT_ERROR: Exception | None = None

try:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS, TopoDS_Shape
except Exception as exc:  # pragma: no cover - depends on the local install
    _OCP_IMPORT_ERROR = exc
else:
    _OCP_IMPORT_ERROR = None


def _require_ocp() -> None:
    if _OCP_IMPORT_ERROR is not None:
        detail = str(_OCP_IMPORT_ERROR) or type(_OCP_IMPORT_ERROR).__name__
        raise OcpUnavailable(
            "OCP is required for B-Rep measurement but could not be imported "
            f"({detail}). Install the CAD extra, including build123d."
        )


def _validate_shape(shape: Any, *, kind: str = "shape") -> None:
    if shape is None:
        raise InvalidGeometry(f"A {kind} is required.")
    try:
        is_null = shape.IsNull()
    except Exception as exc:
        raise InvalidGeometry(
            f"Expected an OCP TopoDS_Shape {kind}, got {type(shape).__name__}; "
            f"the shape could not be inspected: {exc}"
        ) from exc
    if is_null:
        raise InvalidGeometry(f"The supplied {kind} is null.")


def _rounded(value: float) -> float:
    """Return a stable, JSON-friendly float without negative zero."""

    result = round(float(value), 9)
    return 0.0 if result == 0 else result


def _box_bounds(box: Bnd_Box) -> tuple[dict[str, float], dict[str, float]]:
    low = box.CornerMin()
    high = box.CornerMax()
    values = (low.X(), low.Y(), low.Z(), high.X(), high.Y(), high.Z())
    if not all(math.isfinite(value) for value in values):
        raise GeometryError("OCCT returned a non-finite bounding box.")
    return (
        {"x": _rounded(values[0]), "y": _rounded(values[1]), "z": _rounded(values[2])},
        {"x": _rounded(values[3]), "y": _rounded(values[4]), "z": _rounded(values[5])},
    )


def bbox_of(shape: TopoDS_Shape) -> tuple[dict[str, float], dict[str, float]]:
    """Return a tight axis-aligned bounding box.

    ``AddOptimal`` is preferred because it accounts for the exact geometry of
    curved faces.  Older OCP versions and unusual shapes which cause that
    algorithm to fail fall back to ``Add``.  A void box is also treated as a
    failed optimal calculation and retried with the fallback.
    """

    _require_ocp()
    _validate_shape(shape)

    optimal_error: Exception | None = None
    try:
        optimal_box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, optimal_box)
        if not optimal_box.IsVoid():
            return _box_bounds(optimal_box)
    except Exception as exc:
        optimal_error = exc

    try:
        fallback_box = Bnd_Box()
        BRepBndLib.Add_s(shape, fallback_box)
        if fallback_box.IsVoid():
            raise InvalidGeometry("OCCT returned an empty bounding box for the shape.")
        return _box_bounds(fallback_box)
    except InvalidGeometry:
        raise
    except Exception as exc:
        if optimal_error is not None:
            raise GeometryError(
                "OCCT could not calculate a bounding box with either AddOptimal or Add: "
                f"{optimal_error}; fallback error: {exc}"
            ) from exc
        raise GeometryError(f"OCCT could not calculate a bounding box: {exc}") from exc


def size_of(low: dict[str, float], high: dict[str, float]) -> dict[str, float]:
    """Return non-negative box dimensions.

    A zero-sized box is valid.  Reversed or non-finite bounds are rejected with
    :class:`InvalidGeometry` rather than leaking a negative dimension.
    """

    try:
        values = {axis: (float(low[axis]), float(high[axis])) for axis in ("x", "y", "z")}
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidGeometry(
            "Bounding-box bounds must contain numeric x, y and z values."
        ) from exc

    for axis, (minimum, maximum) in values.items():
        if not math.isfinite(minimum) or not math.isfinite(maximum):
            raise InvalidGeometry(f"Bounding-box {axis} bounds must be finite.")
        if maximum < minimum:
            raise InvalidGeometry(
                f"Bounding-box maximum {axis} ({maximum}) is below its minimum ({minimum})."
            )

    return {axis: _rounded(maximum - minimum) for axis, (minimum, maximum) in values.items()}


def volume_of(shape: TopoDS_Shape) -> float:
    """Return the exact signed-volume magnitude in the shape's native units."""

    _require_ocp()
    _validate_shape(shape)
    props = GProp_GProps()
    try:
        BRepGProp.VolumeProperties_s(shape, props)
    except Exception as exc:
        raise GeometryError(f"OCCT could not calculate volume properties: {exc}") from exc
    value = float(props.Mass())
    if not math.isfinite(value):
        raise GeometryError("OCCT returned a non-finite volume.")
    return abs(value)


def surface_area_of(shape: TopoDS_Shape) -> float:
    """Return the exact surface area in the shape's native units squared."""

    _require_ocp()
    _validate_shape(shape)
    props = GProp_GProps()
    try:
        BRepGProp.SurfaceProperties_s(shape, props)
    except Exception as exc:
        raise GeometryError(f"OCCT could not calculate surface properties: {exc}") from exc
    value = float(props.Mass())
    if not math.isfinite(value):
        raise GeometryError("OCCT returned a non-finite surface area.")
    return abs(value)


def centroid_of(shape: TopoDS_Shape) -> dict[str, float]:
    """Return the volume centre of mass in the shape's native units."""

    _require_ocp()
    _validate_shape(shape)
    props = GProp_GProps()
    try:
        BRepGProp.VolumeProperties_s(shape, props)
        centre = props.CentreOfMass()
        values = (centre.X(), centre.Y(), centre.Z())
    except Exception as exc:
        raise GeometryError(f"OCCT could not calculate the centre of mass: {exc}") from exc
    if not all(math.isfinite(value) for value in values):
        raise GeometryError("OCCT returned a non-finite centre of mass.")
    return {"x": _rounded(values[0]), "y": _rounded(values[1]), "z": _rounded(values[2])}


def face_area(face: Any) -> float:
    _require_ocp()
    _validate_shape(face, kind="face")
    props = GProp_GProps()
    try:
        BRepGProp.SurfaceProperties_s(face, props)
    except Exception as exc:
        raise GeometryError(f"OCCT could not calculate face area: {exc}") from exc
    value = float(props.Mass())
    if not math.isfinite(value):
        raise GeometryError("OCCT returned a non-finite face area.")
    return abs(value)


def face_centroid(face: Any) -> tuple[float, float, float]:
    _require_ocp()
    _validate_shape(face, kind="face")
    props = GProp_GProps()
    try:
        BRepGProp.SurfaceProperties_s(face, props)
        point = props.CentreOfMass()
        values = (point.X(), point.Y(), point.Z())
    except Exception as exc:
        raise GeometryError(f"OCCT could not calculate face centroid: {exc}") from exc
    if not all(math.isfinite(value) for value in values):
        raise GeometryError("OCCT returned a non-finite face centroid.")
    return values


def face_surface_type(face: Any) -> str:
    _require_ocp()
    _validate_shape(face, kind="face")
    try:
        surface = BRepAdaptor_Surface(face)
        value = str(surface.GetType()).lower()
    except Exception as exc:
        raise GeometryError(f"OCCT could not classify the face surface: {exc}") from exc
    for name in ("plane", "cylinder", "cone", "torus", "sphere", "bspline"):
        if name in value:
            return name
    return "other"


def topology_count(shape: TopoDS_Shape, kind: Any) -> int:
    _require_ocp()
    _validate_shape(shape)
    try:
        explorer = TopExp_Explorer(shape, kind)
    except Exception as exc:
        raise GeometryError(f"OCCT could not inspect shape topology: {exc}") from exc
    count = 0
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def count_all(shape: TopoDS_Shape) -> dict[str, int]:
    return {
        "solids": topology_count(shape, TopAbs_SOLID),
        "shells": topology_count(shape, TopAbs_SHELL),
        "faces": topology_count(shape, TopAbs_FACE),
        "edges": topology_count(shape, TopAbs_EDGE),
        "vertices": topology_count(shape, TopAbs_VERTEX),
    }


def as_face(shape: Any) -> Any:
    _require_ocp()
    _validate_shape(shape)
    try:
        return TopoDS.Face(shape)
    except Exception as exc:
        raise InvalidGeometry(f"Could not convert the supplied shape to a face: {exc}") from exc
