"""Evidence-based feature recognition (ported math, typed output).

Ported from the previous ``feature_recognition.py``: analytic surfaces are
grouped by axis line, the material side decides hole vs boss, and every
feature carries evidence and a confidence. Output items match the ``Feature``
contract (``id``, ``type``, ``confidence``, ``diameter_mm``, ``depth_mm``...).
"""

from __future__ import annotations

import hashlib
import math
from collections import defaultdict
from typing import Any

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_SurfaceType
from OCP.gp import gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_ON, TopAbs_OUT
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _vec(x: float, y: float, z: float) -> dict[str, float]:
    return {"x": _round(x), "y": _round(y), "z": _round(z)}


def _bbox(shape: Any) -> tuple[dict[str, float], dict[str, float]]:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    low, high = box.CornerMin(), box.CornerMax()
    return (
        {"x": low.X(), "y": low.Y(), "z": low.Z()},
        {"x": high.X(), "y": high.Y(), "z": high.Z()},
    )


def _area(face: Any) -> float:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return float(props.Mass())


def _centroid(face: Any) -> tuple[float, float, float]:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    point = props.CentreOfMass()
    return point.X(), point.Y(), point.Z()


def _normalise_axis(direction: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = direction
    length = math.sqrt(x * x + y * y + z * z) or 1.0
    x, y, z = x / length, y / length, z / length
    for component in (x, y, z):
        if abs(component) > 1e-8:
            if component < 0:
                x, y, z = -x, -y, -z
            break
    return x, y, z


def _axis_key(direction: tuple[float, float, float], location: tuple[float, float, float]) -> str:
    dx, dy, dz = _normalise_axis(direction)
    dot = dx * location[0] + dy * location[1] + dz * location[2]
    px, py, pz = location[0] - dx * dot, location[1] - dy * dot, location[2] - dz * dot
    return f"{dx:.4f},{dy:.4f},{dz:.4f}|{px:.3f},{py:.3f},{pz:.3f}"


def _projection(value: tuple[float, float, float], axis: tuple[float, float, float]) -> float:
    return value[0] * axis[0] + value[1] * axis[1] + value[2] * axis[2]


def _bbox_corners(
    low: dict[str, float], high: dict[str, float]
) -> list[tuple[float, float, float]]:
    return [
        (low["x"], low["y"], low["z"]),
        (high["x"], low["y"], low["z"]),
        (low["x"], high["y"], low["z"]),
        (high["x"], high["y"], low["z"]),
        (low["x"], low["y"], high["z"]),
        (high["x"], low["y"], high["z"]),
        (low["x"], high["y"], high["z"]),
        (high["x"], high["y"], high["z"]),
    ]


def _face_surface(face: Any) -> dict[str, Any]:
    adaptor = BRepAdaptor_Surface(face)
    surface_type = adaptor.GetType()
    result: dict[str, Any] = {"type": "other", "surface_type": str(surface_type)}
    if surface_type == GeomAbs_SurfaceType.GeomAbs_Plane:
        plane = adaptor.Plane()
        axis = plane.Axis()
        location, direction = axis.Location(), axis.Direction()
        result.update(
            type="planar",
            origin=_vec(location.X(), location.Y(), location.Z()),
            normal=_vec(direction.X(), direction.Y(), direction.Z()),
        )
    elif surface_type == GeomAbs_SurfaceType.GeomAbs_Cylinder:
        cylinder = adaptor.Cylinder()
        axis = cylinder.Axis()
        location, direction = axis.Location(), axis.Direction()
        result.update(
            type="cylindrical",
            axis=_vec(direction.X(), direction.Y(), direction.Z()),
            axis_location=_vec(location.X(), location.Y(), location.Z()),
            radius=float(cylinder.Radius()),
        )
    elif surface_type == GeomAbs_SurfaceType.GeomAbs_Cone:
        cone = adaptor.Cone()
        axis = cone.Axis()
        location, direction = axis.Location(), axis.Direction()
        result.update(
            type="conical",
            axis=_vec(direction.X(), direction.Y(), direction.Z()),
            axis_location=_vec(location.X(), location.Y(), location.Z()),
            semi_angle_deg=math.degrees(float(cone.SemiAngle())),
            reference_radius=float(cone.RefRadius()),
        )
    elif surface_type == GeomAbs_SurfaceType.GeomAbs_Torus:
        torus = adaptor.Torus()
        axis = torus.Axis()
        location, direction = axis.Location(), axis.Direction()
        result.update(
            type="toroidal",
            axis=_vec(direction.X(), direction.Y(), direction.Z()),
            axis_location=_vec(location.X(), location.Y(), location.Z()),
            major_radius=float(torus.MajorRadius()),
            minor_radius=float(torus.MinorRadius()),
        )
    elif surface_type == GeomAbs_SurfaceType.GeomAbs_Sphere:
        result.update(type="spherical", radius=float(adaptor.Sphere().Radius()))
    return result


def _edges_of_face(face: Any) -> list[Any]:
    from OCP.TopAbs import TopAbs_WIRE

    edges: list[Any] = []
    wire_explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while wire_explorer.More():
        wire = TopoDS.Wire(wire_explorer.Current())
        edge_explorer = TopExp_Explorer(wire, TopAbs_EDGE)
        while edge_explorer.More():
            edges.append(TopoDS.Edge(edge_explorer.Current()))
            edge_explorer.Next()
        wire_explorer.Next()
    return edges


def _shares_edge(left: list[Any], right: list[Any]) -> bool:
    return any(a.IsSame(b) for a in left for b in right)


def _solid_side(shape: Any, point: tuple[float, float, float]) -> str:
    try:
        classifier = BRepClass3d_SolidClassifier(shape, gp_Pnt(*point), 1e-6)
        state = classifier.State()
        if state == TopAbs_IN:
            return "in"
        if state == TopAbs_OUT:
            return "out"
        if state == TopAbs_ON:
            return "on"
    except Exception:
        pass
    return "unknown"


def _stable_id(feature_type: str, key: str, index: int) -> str:
    digest = hashlib.sha1(f"{feature_type}|{key}".encode()).hexdigest()[:8].upper()
    return f"F-{index + 1:03d}-{digest}"


def recognize_features(shape: Any, conversion_factor: float = 1.0) -> dict[str, Any]:
    """Recognize manufacturing features from a STEP shape (ported math)."""

    warnings: list[dict[str, Any]] = []
    faces: list[dict[str, Any]] = []
    face_objects: list[Any] = []
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        low, high = _bbox(face)
        info = _face_surface(face)
        info.update(
            face_id=f"face_{len(faces):04d}",
            area=_round(_area(face), 5),
            bbox={"min": low, "max": high},
            centroid=list(_centroid(face)),
        )
        faces.append(info)
        face_objects.append(face)
        explorer.Next()

    edge_lists = [_edges_of_face(face) for face in face_objects]
    adjacency: list[list[int]] = [[] for _ in faces]
    for i in range(len(faces)):
        for j in range(i + 1, len(faces)):
            if _shares_edge(edge_lists[i], edge_lists[j]):
                adjacency[i].append(j)
                adjacency[j].append(i)

    shape_low, shape_high = _bbox(shape)
    shape_size = {
        "x": shape_high["x"] - shape_low["x"],
        "y": shape_high["y"] - shape_low["y"],
        "z": shape_high["z"] - shape_low["z"],
    }
    raw: list[dict[str, Any]] = []
    used_keys: set[str] = set()

    def add(feature_type: str, key: str, confidence: float, payload: dict[str, Any]) -> None:
        if key in used_keys:
            return
        used_keys.add(key)
        raw.append(
            {
                "id": _stable_id(feature_type, key, len(raw)),
                "type": feature_type,
                "confidence": max(0.0, min(1.0, confidence)),
                "review_state": "raw",
                **payload,
            }
        )

    # --- Cylinder groups -> holes / counterbores -----------------------------
    cylinder_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for index, info in enumerate(faces):
        if info["type"] != "cylindrical":
            continue
        axis = tuple(info["axis"].values())
        location = tuple(info["axis_location"].values())
        entry = dict(info)
        entry.update(index=index, axis_tuple=axis, location_tuple=location)
        cylinder_groups[_axis_key(axis, location)].append(entry)

    for group_key, group in cylinder_groups.items():
        group.sort(key=lambda item: item["radius"], reverse=True)
        primary = group[0]
        axis = primary["axis_tuple"]
        radius = primary["radius"]
        centre = tuple(primary["centroid"])
        radial = (
            centre[0] - primary["location_tuple"][0],
            centre[1] - primary["location_tuple"][1],
            centre[2] - primary["location_tuple"][2],
        )
        radial_length = math.sqrt(sum(v * v for v in radial))
        if radial_length > 1e-8:
            radial = tuple(v / radial_length for v in radial)
            probe = (
                centre[0] - radial[0] * min(radius * 0.25, 0.25),
                centre[1] - radial[1] * min(radius * 0.25, 0.25),
                centre[2] - radial[2] * min(radius * 0.25, 0.25),
            )
        else:
            probe = centre
        side = _solid_side(shape, probe)
        planar_neighbours = [j for j in adjacency[primary["index"]] if faces[j]["type"] == "planar"]
        is_hole = side == "out" or (side == "unknown" and bool(planar_neighbours))
        if not is_hole:
            continue
        projections: list[float] = []
        for item in group:
            low, high = item["bbox"]["min"], item["bbox"]["max"]
            projections.extend(_projection(corner, axis) for corner in _bbox_corners(low, high))
        span = max(projections) - min(projections)
        axis_extent = max(
            abs(shape_size["x"] * axis[0]),
            abs(shape_size["y"] * axis[1]),
            abs(shape_size["z"] * axis[2]),
        )
        through = bool(axis_extent and span >= axis_extent * 0.88)
        counterbore = False
        secondary_radius = None
        if len(group) > 1:
            secondary_radius = group[-1]["radius"]
            counterbore = abs(radius - secondary_radius) > max(1e-4, radius * 0.02)
        feature_type = (
            "counterbore" if counterbore else ("through_hole" if through else "blind_hole")
        )
        dimensions: dict[str, float] = {
            "diameter_mm": _round(2.0 * radius * conversion_factor),
            "depth_mm": _round(span * conversion_factor),
        }
        if counterbore and secondary_radius is not None:
            dimensions["major_diameter_mm"] = dimensions["diameter_mm"]
            dimensions["secondary_diameter_mm"] = _round(2.0 * secondary_radius * conversion_factor)
        add(
            feature_type,
            group_key,
            0.92 if through else 0.82,
            {
                "diameter_mm": dimensions.get("diameter_mm"),
                "depth_mm": dimensions.get("depth_mm"),
                "extra_dimensions": dimensions,
                "axis": _vec(*axis),
                "location": _vec(*primary["centroid"]),
                "accessibility": "open" if through else "restricted",
                "through": through,
                "evidence": {
                    "surface": "cylinder",
                    "axis_line": group_key,
                    "material_side": side,
                    "adjacent_face_ids": [faces[j]["face_id"] for j in adjacency[primary["index"]]],
                    "face_ids": [item["face_id"] for item in group],
                },
            },
        )

    # --- Fillets (cylindrical between non-parallel planes) --------------------
    hole_face_ids: set[str] = set()
    for feature in raw:
        if feature["type"] in {"through_hole", "blind_hole", "counterbore", "countersink"}:
            hole_face_ids.update(feature["evidence"].get("face_ids", []))
    for index, info in enumerate(faces):
        if info["type"] != "cylindrical" or info["face_id"] in hole_face_ids:
            continue
        planar_neighbours = [j for j in adjacency[index] if faces[j]["type"] == "planar"]
        if len(planar_neighbours) < 2:
            continue
        normals = [tuple(faces[j]["normal"].values()) for j in planar_neighbours]
        non_parallel = any(
            abs(sum(a * b for a, b in zip(normals[0], other, strict=False))) < 0.95
            for other in normals[1:]
        )
        if not non_parallel:
            continue
        add(
            "fillet",
            f"{info['face_id']}|{info['radius']:.4f}",
            0.76,
            {
                "diameter_mm": None,
                "depth_mm": None,
                "extra_dimensions": {
                    "corner_radius_mm": _round(info["radius"] * conversion_factor)
                },
                "axis": info["axis"],
                "location": _vec(*info["centroid"]),
                "accessibility": "open",
                "evidence": {
                    "surface": "cylinder",
                    "adjacent_face_ids": [faces[j]["face_id"] for j in planar_neighbours],
                    "face_ids": [info["face_id"]],
                },
            },
        )

    # --- Chamfers (narrow planar transitions) ---------------------------------
    planar_indices = [i for i, info in enumerate(faces) if info["type"] == "planar"]
    max_planar_area = max((faces[i]["area"] for i in planar_indices), default=0.0)
    for index, info in enumerate(faces):
        if info["type"] != "planar":
            continue
        if max_planar_area and info["area"] > max_planar_area * 0.25:
            continue
        normal = tuple(info["normal"].values())
        if max(abs(c) for c in normal) > 0.98:
            continue
        planar_neighbours = [j for j in adjacency[index] if faces[j]["type"] == "planar"]
        angled = [
            j
            for j in planar_neighbours
            if abs(
                sum(a * b for a, b in zip(normal, tuple(faces[j]["normal"].values()), strict=False))
            )
            < 0.95
        ]
        if len(angled) < 2:
            continue
        add(
            "chamfer",
            f"{info['face_id']}|chamfer",
            0.68,
            {
                "diameter_mm": None,
                "depth_mm": None,
                "extra_dimensions": {
                    "chamfer_distance_mm": _round(math.sqrt(info["area"]) * conversion_factor)
                },
                "location": _vec(*info["centroid"]),
                "accessibility": "open",
                "evidence": {
                    "surface": "plane",
                    "adjacent_face_ids": [faces[j]["face_id"] for j in angled],
                    "face_ids": [info["face_id"]],
                },
            },
        )

    # --- Countersinks / conical chamfers ---------------------------------------
    for index, info in enumerate(faces):
        if info["type"] != "conical":
            continue
        adjacent_cylinders = [j for j in adjacency[index] if faces[j]["type"] == "cylindrical"]
        adjacent_planes = [j for j in adjacency[index] if faces[j]["type"] == "planar"]
        cone_axis_key = _axis_key(
            tuple(info["axis"].values()), tuple(info["axis_location"].values())
        )
        coaxial = [
            item
            for item in cylinder_groups.get(cone_axis_key, [])
            if item["face_id"] != info["face_id"]
        ]
        if adjacent_cylinders or coaxial:
            feature_type, confidence = "countersink", 0.86
        elif adjacent_planes:
            feature_type, confidence = "chamfer", 0.72
        else:
            feature_type, confidence = "chamfer", 0.55
        add(
            feature_type,
            f"{info['face_id']}|{info['reference_radius']:.4f}",
            confidence,
            {
                "diameter_mm": None,
                "depth_mm": None,
                "extra_dimensions": {
                    "angle_deg": _round(90.0 - info["semi_angle_deg"], 3),
                    "chamfer_distance_mm": _round(info["reference_radius"] * conversion_factor),
                },
                "axis": info["axis"],
                "location": _vec(*info["centroid"]),
                "accessibility": "open",
                "evidence": {
                    "surface": "cone",
                    "semi_angle_deg": _round(info["semi_angle_deg"]),
                    "adjacent_face_ids": [faces[j]["face_id"] for j in adjacency[index]],
                    "face_ids": [info["face_id"]],
                },
            },
        )

    # --- Toroidal fillets -------------------------------------------------------
    for info in faces:
        if info["type"] != "toroidal":
            continue
        add(
            "fillet",
            info["face_id"],
            0.82,
            {
                "diameter_mm": None,
                "depth_mm": None,
                "extra_dimensions": {
                    "corner_radius_mm": _round(info["minor_radius"] * conversion_factor)
                },
                "axis": info["axis"],
                "location": _vec(*info["centroid"]),
                "accessibility": "open",
                "evidence": {"surface": "torus", "face_ids": [info["face_id"]]},
            },
        )

    # --- Pockets / slots (recessed planar bottoms) ------------------------------
    for index in planar_indices:
        info = faces[index]
        neighbours = adjacency[index]
        planar_neighbours = [j for j in neighbours if faces[j]["type"] == "planar"]
        wall_neighbours = [
            j for j in neighbours if faces[j]["type"] in {"planar", "cylindrical", "conical"}
        ]
        if len(wall_neighbours) < 3 or info["area"] >= max_planar_area * 0.9:
            continue
        normal = tuple(info["normal"].values())
        offset = _projection(tuple(info["origin"].values()), normal)
        projections = [
            _projection(corner, normal) for corner in _bbox_corners(shape_low, shape_high)
        ]
        boundary_tolerance = max(0.05 * conversion_factor, 0.05)
        if (
            abs(offset - min(projections)) <= boundary_tolerance
            or abs(offset - max(projections)) <= boundary_tolerance
        ):
            continue
        parallel_opening = False
        for other_index in planar_indices:
            if other_index == index:
                continue
            other = faces[other_index]
            other_normal = tuple(other["normal"].values())
            if abs(sum(a * b for a, b in zip(normal, other_normal, strict=False))) < 0.99:
                continue
            other_offset = _projection(tuple(other["origin"].values()), normal)
            if abs(other_offset - offset) <= boundary_tolerance:
                continue
            if other["area"] > info["area"] * 1.15:
                parallel_opening = True
                break
        if not parallel_opening:
            continue
        if any(faces[j]["area"] > info["area"] * 1.15 for j in neighbours):
            continue
        low, high = info["bbox"]["min"], info["bbox"]["max"]
        dx, dy = high["x"] - low["x"], high["y"] - low["y"]
        aspect = max(dx, dy) / max(min(dx, dy), 1e-6)
        feature_type = (
            "open_slot"
            if aspect >= 3.0
            else ("rectangular_pocket" if planar_neighbours else "complex_pocket")
        )
        add(
            feature_type,
            f"{info['face_id']}|{low['x']:.3f},{low['y']:.3f},{low['z']:.3f}",
            0.70,
            {
                "diameter_mm": None,
                "depth_mm": None,
                "extra_dimensions": {
                    "width_mm": _round(dx * conversion_factor),
                    "length_mm": _round(dy * conversion_factor),
                },
                "axis": info["normal"],
                "location": _vec(*info["centroid"]),
                "accessibility": "restricted",
                "evidence": {
                    "surface": "plane",
                    "wall_neighbour_count": len(wall_neighbours),
                    "aspect_ratio": _round(aspect, 3),
                    "face_ids": [info["face_id"]],
                },
            },
        )

    # --- Steps / shoulders --------------------------------------------------------
    for i, first in enumerate(planar_indices):
        first_info = faces[first]
        first_axis = _normalise_axis(tuple(first_info["normal"].values()))
        first_offset = _projection(tuple(first_info["origin"].values()), first_axis)
        for second in planar_indices[i + 1 :]:
            second_info = faces[second]
            second_axis = _normalise_axis(tuple(second_info["normal"].values()))
            if sum(a * b for a, b in zip(first_axis, second_axis, strict=False)) < 0.999:
                continue
            second_offset = _projection(tuple(second_info["origin"].values()), first_axis)
            if abs(second_offset - first_offset) <= max(0.25 * conversion_factor, 0.1):
                continue
            if first not in adjacency[second] and second not in adjacency[first]:
                continue
            add(
                "step",
                f"{first_info['face_id']}|{second_info['face_id']}",
                0.68,
                {
                    "diameter_mm": None,
                    "depth_mm": None,
                    "extra_dimensions": {
                        "height_mm": _round(abs(second_offset - first_offset) * conversion_factor)
                    },
                    "axis": _vec(*first_axis),
                    "location": _vec(*first_info["centroid"]),
                    "accessibility": "open",
                    "evidence": {
                        "surface": "parallel_planes",
                        "offset_delta_mm": _round(
                            abs(second_offset - first_offset) * conversion_factor
                        ),
                        "face_ids": [first_info["face_id"], second_info["face_id"]],
                    },
                },
            )

    return {
        "features": raw,
        "faces": faces,
        "warnings": warnings,
        "adjacency_stats": {"faces": len(faces)},
    }
