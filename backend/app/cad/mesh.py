"""Triangle-mesh creation and reduction for the CAD model pipeline."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class MeshCreationError(Exception):
    """A CAD model could not be tessellated into a triangle mesh."""


def tessellate_shape(shape: Any, deflection: float, angle: float) -> Any:
    """Tessellate an OCCT shape and return one indexed trimesh mesh."""

    try:
        from OCP.BRep import BRep_Tool
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS
    except Exception as exc:  # pragma: no cover - depends on native install
        raise MeshCreationError(f"OCP tessellation support is unavailable: {exc}") from exc

    if deflection <= 0:
        raise MeshCreationError("tessellation deflection must be positive")
    try:
        BRepMesh_IncrementalMesh(shape, float(deflection), False, float(angle), True)
    except Exception as exc:
        raise MeshCreationError(f"OCP could not tessellate the shape: {exc}") from exc

    vertices: list[tuple[float, float, float]] = []
    triangles: list[tuple[int, int, int]] = []
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        location = TopLoc_Location()
        triangulation = BRep_Tool.Triangulation_s(face, location)
        if triangulation is not None:
            transform = location.Transformation()
            offset = len(vertices)
            for index in range(1, triangulation.NbNodes() + 1):
                point = triangulation.Node(index).Transformed(transform)
                vertices.append((point.X(), point.Y(), point.Z()))
            for index in range(1, triangulation.NbTriangles() + 1):
                triangle = triangulation.Triangle(index).Get()
                triangles.append(
                    (
                        offset + int(triangle[0]) - 1,
                        offset + int(triangle[1]) - 1,
                        offset + int(triangle[2]) - 1,
                    )
                )
        explorer.Next()

    if not vertices or not triangles:
        raise MeshCreationError("the CAD shape produced an empty triangle mesh")
    return _trimesh_from_arrays(vertices, triangles)


def load_stl_mesh(path: Path | str) -> Any:
    """Load an STL file as one processed, indexed trimesh mesh."""

    try:
        import trimesh
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise MeshCreationError("trimesh is required to read STL files") from exc

    source_path = Path(path)
    try:
        loaded = trimesh.load(source_path, file_type="stl", force="mesh", process=True)
    except Exception as exc:
        raise MeshCreationError(f"the STL file could not be read: {exc}") from exc
    if isinstance(loaded, trimesh.Scene):
        loaded = trimesh.util.concatenate(tuple(loaded.geometry.values()))
    if not isinstance(loaded, trimesh.Trimesh) or not len(loaded.faces):
        raise MeshCreationError("the STL file contains no triangles")
    loaded.merge_vertices()
    loaded.remove_unreferenced_vertices()
    return loaded


def _trimesh_from_arrays(
    vertices: list[tuple[float, float, float]], triangles: list[tuple[int, int, int]]
) -> Any:
    try:
        import trimesh
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise MeshCreationError("trimesh is required to build the model mesh") from exc

    try:
        mesh = trimesh.Trimesh(
            vertices=np.asarray(vertices, dtype=np.float64),
            faces=np.asarray(triangles, dtype=np.int64),
            process=True,
            validate=True,
        )
        mesh.merge_vertices()
        mesh.remove_unreferenced_vertices()
        mesh.update_faces(mesh.nondegenerate_faces())
        mesh.remove_unreferenced_vertices()
    except Exception as exc:
        raise MeshCreationError(f"the tessellated mesh is invalid: {exc}") from exc
    if not len(mesh.faces):
        raise MeshCreationError("the tessellated mesh contains no valid triangles")
    return mesh


def simplify_mesh(mesh: Any, target_triangles: int) -> tuple[Any, bool]:
    """Reduce a mesh to ``target_triangles`` when the optional reducer is present."""

    if target_triangles <= 0 or len(mesh.faces) <= target_triangles:
        return mesh, False
    try:
        reduced = mesh.simplify_quadric_decimation(face_count=int(target_triangles), aggression=5)
    except Exception as exc:
        logger.warning("CAD mesh decimation was unavailable: %s", exc)
        return mesh, False
    if reduced is None or not len(reduced.faces):
        logger.warning("CAD mesh decimation produced an empty mesh; retaining the source mesh")
        return mesh, False
    reduced.merge_vertices()
    reduced.remove_unreferenced_vertices()
    return reduced, True


def mesh_counts(mesh: Any) -> tuple[int, int]:
    return len(mesh.vertices), len(mesh.faces)
