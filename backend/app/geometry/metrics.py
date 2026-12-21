"""Plain-dictionary geometry metadata for B-Rep solids and triangle meshes.

All returned lengths are millimetres, volumes are cubic centimetres and areas
are square centimetres.  ``conversion_factor`` is the number of millimetres in
one native/source length unit (for example, ``25.4`` for an inch-based model).
The factor is applied to lengths, squared for areas and cubed for volumes.
"""

from __future__ import annotations

import math
import operator
from collections import Counter
from collections.abc import Iterable, Sequence
from typing import Any

from app.analysis.cad.geometry import (
    GeometryError,
    InvalidGeometry,
    OcpUnavailable,
    bbox_of,
    centroid_of,
    count_all,
    surface_area_of,
    volume_of,
)


class InvalidUnitConversion(GeometryError, ValueError):
    """The source-to-millimetre conversion factor is invalid."""


class InvalidMesh(InvalidGeometry):
    """The supplied mesh cannot be interpreted as indexed triangle geometry."""


def _validate_conversion_factor(value: float) -> float:
    if isinstance(value, bool):
        raise InvalidUnitConversion("conversion_factor must be a positive finite number.")
    try:
        factor = float(value)
    except (TypeError, ValueError) as exc:
        raise InvalidUnitConversion("conversion_factor must be a positive finite number.") from exc
    if not math.isfinite(factor) or factor <= 0:
        raise InvalidUnitConversion(
            f"conversion_factor must be greater than zero and finite; got {value!r}."
        )
    return factor


def _validate_source_type(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidGeometry("source_type must be a non-empty string.")
    return value.strip()


def _clean_float(value: float) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise GeometryError("Geometry calculation produced a non-finite value.")
    rounded = round(number, 9)
    return 0.0 if rounded == 0 else rounded


def _scaled(value: float, factor: float, exponent: int = 1) -> float:
    try:
        scale = factor**exponent
        scaled = float(value) * scale
    except OverflowError as exc:
        raise InvalidUnitConversion(
            "The conversion factor is too large for the supplied geometry."
        ) from exc
    if not math.isfinite(scaled):
        raise InvalidUnitConversion("The conversion factor produces non-finite geometry metrics.")
    return scaled


def _point_to_vector(point: Sequence[float]) -> tuple[float, float, float]:
    try:
        if len(point) != 3:
            raise ValueError
        values = tuple(float(coordinate) for coordinate in point)
    except (TypeError, ValueError) as exc:
        raise InvalidMesh(
            "Each mesh vertex must contain exactly three numeric coordinates."
        ) from exc
    if not all(math.isfinite(coordinate) for coordinate in values):
        raise InvalidMesh("Mesh vertex coordinates must all be finite.")
    return values  # type: ignore[return-value]


def _subtract(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (left[0] - right[0], left[1] - right[1], left[2] - right[2])


def _cross(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


def _dot(left: tuple[float, float, float], right: tuple[float, float, float]) -> float:
    return left[0] * right[0] + left[1] * right[1] + left[2] * right[2]


def _add(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (left[0] + right[0], left[1] + right[1], left[2] + right[2])


def _scale(vector: tuple[float, float, float], factor: float) -> tuple[float, float, float]:
    return (vector[0] * factor, vector[1] * factor, vector[2] * factor)


def _triangle_metrics(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
    third: tuple[float, float, float],
) -> tuple[float, tuple[float, float, float], tuple[float, float, float]]:
    cross = _cross(_subtract(second, first), _subtract(third, first))
    double_area = math.sqrt(_dot(cross, cross))
    area = double_area / 2.0
    return area, cross, (first, second, third)


def _face_indices(face: Any, vertex_count: int, face_number: int) -> list[int]:
    try:
        raw_indices = list(face)
    except TypeError as exc:
        raise InvalidMesh(f"Mesh face {face_number} must be a sequence of vertex indices.") from exc
    if len(raw_indices) < 3:
        raise InvalidMesh(f"Mesh face {face_number} must contain at least three vertex indices.")

    indices: list[int] = []
    for raw_index in raw_indices:
        if isinstance(raw_index, bool):
            raise InvalidMesh(f"Mesh face {face_number} contains a boolean vertex index.")
        try:
            index = operator.index(raw_index)
        except TypeError as exc:
            raise InvalidMesh(
                f"Mesh face {face_number} contains a non-integer vertex index."
            ) from exc
        if index < 0 or index >= vertex_count:
            raise InvalidMesh(
                f"Mesh face {face_number} references vertex {index}, but only "
                f"{vertex_count} vertices were supplied."
            )
        indices.append(index)
    return indices


def _bbox_for_points(
    points: list[tuple[float, float, float]],
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    if not points:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    minimum = tuple(min(point[axis] for point in points) for axis in range(3))
    maximum = tuple(max(point[axis] for point in points) for axis in range(3))
    return minimum, maximum  # type: ignore[return-value]


def _metric_contract(
    *,
    source_type: str,
    conversion_factor: float,
    bbox_min_native: tuple[float, float, float],
    bbox_max_native: tuple[float, float, float],
    volume_native: float,
    area_native: float,
    centroid_native: tuple[float, float, float],
    extra: dict[str, Any],
) -> dict[str, Any]:
    bbox_min_mm = tuple(
        _clean_float(_scaled(value, conversion_factor)) for value in bbox_min_native
    )
    bbox_max_mm = tuple(
        _clean_float(_scaled(value, conversion_factor)) for value in bbox_max_native
    )
    bbox_mm = {
        axis: _clean_float(bbox_max_mm[index] - bbox_min_mm[index])
        for index, axis in enumerate(("x", "y", "z"))
    }
    bbox_in = {axis: _clean_float(value / 25.4) for axis, value in bbox_mm.items()}

    volume_cm3 = _clean_float(_scaled(volume_native, conversion_factor, 3) / 1000.0)
    surface_area_cm2 = _clean_float(_scaled(area_native, conversion_factor, 2) / 100.0)
    center_of_mass_mm = {
        axis: _clean_float(_scaled(value, conversion_factor))
        for axis, value in zip(("x", "y", "z"), centroid_native, strict=True)
    }

    result: dict[str, Any] = {
        "bbox_mm": bbox_mm,
        "bbox_in": bbox_in,
        "volume_cm3": volume_cm3,
        "surface_area_cm2": surface_area_cm2,
        "center_of_mass_mm": center_of_mass_mm,
        "source_type": source_type,
        "bbox_min_mm": dict(zip(("x", "y", "z"), bbox_min_mm, strict=True)),
        "bbox_max_mm": dict(zip(("x", "y", "z"), bbox_max_mm, strict=True)),
        "conversion_factor": conversion_factor,
        "units": {
            "length": "mm",
            "bbox": "mm",
            "bbox_in": "in",
            "volume": "cm3",
            "area": "cm2",
            "surface_area": "cm2",
            "center_of_mass": "mm",
            "conversion_factor_to_mm": conversion_factor,
        },
    }
    result.update(extra)
    return result


def extract_shape_metrics(
    shape: Any,
    source_type: str = "brep",
    conversion_factor: float = 1.0,
) -> dict[str, Any]:
    """Measure an OCP B-Rep solid (or compound of solids).

    ``conversion_factor`` converts one native length unit to millimetres.  A
    compound is measured as the aggregate of all contained solids, which is
    useful for multi-body STEP files.
    """

    factor = _validate_conversion_factor(conversion_factor)
    normalized_source_type = _validate_source_type(source_type)

    try:
        low, high = bbox_of(shape)
        volume = volume_of(shape)
        area = surface_area_of(shape)
        centroid = centroid_of(shape)
        counts = count_all(shape)
    except OcpUnavailable:
        raise
    except InvalidGeometry:
        raise
    except GeometryError as exc:
        raise GeometryError(f"Could not measure the supplied B-Rep shape: {exc}") from exc

    solid_count = counts["solids"]
    volume_available = solid_count > 0
    centroid_available = solid_count > 0 and volume > 0.0
    if not centroid_available:
        centroid = {"x": 0.0, "y": 0.0, "z": 0.0}

    bbox_min_native = (low["x"], low["y"], low["z"])
    bbox_max_native = (high["x"], high["y"], high["z"])
    centroid_native = (centroid["x"], centroid["y"], centroid["z"])
    return _metric_contract(
        source_type=normalized_source_type,
        conversion_factor=factor,
        bbox_min_native=bbox_min_native,
        bbox_max_native=bbox_max_native,
        volume_native=volume,
        area_native=area,
        centroid_native=centroid_native,
        extra={
            "solid_count": solid_count,
            "shell_count": counts["shells"],
            "face_count": counts["faces"],
            "edge_count": counts["edges"],
            "vertex_count": counts["vertices"],
            "volume_available": volume_available,
            "surface_area_available": True,
            "center_of_mass_available": centroid_available,
            "centroid_method": "volume" if centroid_available else "unavailable",
        },
    )


def extract_mesh_metrics(
    vertices: Iterable[Sequence[float]],
    faces: Iterable[Sequence[int]],
    source_type: str = "mesh",
    conversion_factor: float = 1.0,
) -> dict[str, Any]:
    """Measure an indexed triangle mesh without requiring third-party packages.

    Vertices are ``(x, y, z)`` tuples and faces contain three vertex indices.
    Polygonal faces are triangulated as a fan.  Closed, consistently-oriented
    meshes receive a volume and volume centroid.  Open, degenerate and
    non-manifold meshes return useful area/centroid metadata with explicit
    availability flags rather than raising an opaque geometry error.
    """

    factor = _validate_conversion_factor(conversion_factor)
    normalized_source_type = _validate_source_type(source_type)

    try:
        raw_vertices = list(vertices)
    except TypeError as exc:
        raise InvalidMesh("vertices must be an iterable of 3D points.") from exc
    points = [_point_to_vector(vertex) for vertex in raw_vertices]
    # Work near the local origin.  The signed-tetrahedron volume formula is
    # translation invariant mathematically, but subtracting a large CAD offset
    # first avoids severe floating-point cancellation for meshes far from the
    # coordinate origin.
    origin = points[0] if points else (0.0, 0.0, 0.0)
    local_points = [_subtract(point, origin) for point in points]

    try:
        raw_faces = list(faces)
    except TypeError as exc:
        raise InvalidMesh("faces must be an iterable of indexed faces.") from exc

    edge_counts: Counter[tuple[int, int]] = Counter()
    directed_edge_counts: Counter[tuple[int, int]] = Counter()
    surface_area = 0.0
    area_centroid_sum = (0.0, 0.0, 0.0)
    signed_volume = 0.0
    volume_centroid_sum = (0.0, 0.0, 0.0)
    degenerate_faces = 0
    valid_triangles = 0
    used_vertices: set[int] = set()
    parent = list(range(len(points)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for face_number, raw_face in enumerate(raw_faces, start=1):
        indices = _face_indices(raw_face, len(points), face_number)
        triangles = [
            (indices[0], indices[index], indices[index + 1]) for index in range(1, len(indices) - 1)
        ]
        for first_index, second_index, third_index in triangles:
            first = local_points[first_index]
            second = local_points[second_index]
            third = local_points[third_index]
            area, _, _ = _triangle_metrics(first, second, third)
            if area <= 1e-15:
                degenerate_faces += 1
                continue

            valid_triangles += 1
            surface_area += area
            triangle_centroid = _scale(_add(_add(first, second), third), 1.0 / 3.0)
            area_centroid_sum = _add(area_centroid_sum, _scale(triangle_centroid, area))

            triangle_edges = (
                (first_index, second_index),
                (second_index, third_index),
                (third_index, first_index),
            )
            for left, right in triangle_edges:
                edge = (left, right) if left <= right else (right, left)
                edge_counts[edge] += 1
                directed_edge_counts[(left, right)] += 1
                union(left, right)

            used_vertices.update((first_index, second_index, third_index))

            tetra_volume = _dot(first, _cross(second, third)) / 6.0
            signed_volume += tetra_volume
            tetra_centroid = _scale(_add(_add(first, second), third), 0.25)
            volume_centroid_sum = _add(volume_centroid_sum, _scale(tetra_centroid, tetra_volume))

    boundary_edges = sum(count == 1 for count in edge_counts.values())
    non_manifold_edges = sum(count > 2 for count in edge_counts.values())
    inconsistent_edges = 0
    for (left, right), count in edge_counts.items():
        if count == 2 and (
            directed_edge_counts[(left, right)] != 1 or directed_edge_counts[(right, left)] != 1
        ):
            inconsistent_edges += 1

    watertight = (
        valid_triangles > 0
        and boundary_edges == 0
        and non_manifold_edges == 0
        and degenerate_faces == 0
    )
    orientation_consistent = inconsistent_edges == 0
    volume_available = watertight and orientation_consistent and abs(signed_volume) > 1e-15

    if volume_available:
        centroid = tuple(component / signed_volume for component in volume_centroid_sum)
        centroid_method = "volume"
    elif surface_area > 0.0:
        centroid = tuple(component / surface_area for component in area_centroid_sum)
        centroid_method = "surface_area"
    else:
        centroid = (0.0, 0.0, 0.0)
        centroid_method = "unavailable"

    component_roots = {find(index) for index in used_vertices}
    component_count = len(component_roots)

    mesh_issues: list[dict[str, Any]] = []
    if not raw_vertices:
        mesh_issues.append({"code": "EMPTY_MESH", "message": "The mesh has no vertices."})
    if not raw_faces:
        mesh_issues.append({"code": "NO_FACES", "message": "The mesh has no faces."})
    if degenerate_faces:
        mesh_issues.append(
            {
                "code": "DEGENERATE_FACES",
                "count": degenerate_faces,
                "message": "Zero-area triangles were excluded from area and volume calculations.",
            }
        )
    if boundary_edges:
        mesh_issues.append(
            {
                "code": "OPEN_BOUNDARY",
                "count": boundary_edges,
                "message": "The mesh has edges incident to only one triangle.",
            }
        )
    if non_manifold_edges:
        mesh_issues.append(
            {
                "code": "NON_MANIFOLD_EDGES",
                "count": non_manifold_edges,
                "message": "The mesh has edges incident to more than two triangles.",
            }
        )
    if inconsistent_edges:
        mesh_issues.append(
            {
                "code": "INCONSISTENT_ORIENTATION",
                "count": inconsistent_edges,
                "message": "The mesh winding is inconsistent, so signed volume is unavailable.",
            }
        )

    centroid_native = tuple(centroid[index] + origin[index] for index in range(3))
    bbox_min_native, bbox_max_native = _bbox_for_points(points)
    return _metric_contract(
        source_type=normalized_source_type,
        conversion_factor=factor,
        bbox_min_native=bbox_min_native,
        bbox_max_native=bbox_max_native,
        volume_native=abs(signed_volume) if volume_available else 0.0,
        area_native=surface_area,
        centroid_native=centroid_native,  # type: ignore[arg-type]
        extra={
            "watertight": watertight,
            "is_watertight": watertight,
            "volume_available": volume_available,
            "surface_area_available": True,
            "center_of_mass_available": volume_available,
            "centroid_method": centroid_method,
            "mesh_issues": mesh_issues,
            "mesh_component_count": component_count,
            "triangle_count": valid_triangles,
            "vertex_count": len(points),
            "boundary_edge_count": boundary_edges,
            "non_manifold_edge_count": non_manifold_edges,
            "degenerate_face_count": degenerate_faces,
            "orientation_consistent": orientation_consistent,
        },
    )
