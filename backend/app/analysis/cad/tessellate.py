"""Per-face tessellation with global caps (ported from the previous tree)."""

from __future__ import annotations

from typing import Any

from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from app.analysis.cad.geometry import face_area, face_centroid, face_surface_type

MAX_VERTICES = 2_000_000
MAX_TRIANGLES = 4_000_000


def tessellate(shape: Any, deflection: float, angle: float) -> dict:
    """Mesh every face; returns faces + totals + truncation flag."""

    BRepMesh_IncrementalMesh(shape, deflection, False, angle, True)
    faces: list[dict] = []
    vertex_count = 0
    triangle_count = 0
    truncated = False
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        location = TopLoc_Location()
        triangulation = BRep_Tool.Triangulation_s(face, location)
        face_vertices: list[list[float]] = []
        face_triangles: list[list[int]] = []
        if triangulation is not None:
            transform = location.Transformation()
            remaining_vertices = MAX_VERTICES - vertex_count
            node_count = min(triangulation.NbNodes(), max(0, remaining_vertices))
            for index in range(1, node_count + 1):
                point = triangulation.Node(index).Transformed(transform)
                face_vertices.append(
                    [round(point.X(), 4), round(point.Y(), 4), round(point.Z(), 4)]
                )
            remaining_triangles = MAX_TRIANGLES - triangle_count
            tri_count = min(triangulation.NbTriangles(), max(0, remaining_triangles))
            for index in range(1, tri_count + 1):
                triangle = triangulation.Triangle(index).Get()
                face_triangles.append(
                    [int(triangle[0]) - 1, int(triangle[1]) - 1, int(triangle[2]) - 1]
                )
            if node_count < triangulation.NbNodes() or tri_count < triangulation.NbTriangles():
                truncated = True
            vertex_count += len(face_vertices)
            triangle_count += len(face_triangles)
        faces.append(
            {
                "face_id": f"face_{len(faces):04d}",
                "surface_type": face_surface_type(face),
                "area": round(face_area(face), 4),
                "center": [round(v, 4) for v in face_centroid(face)],
                "vertices": face_vertices,
                "triangles": face_triangles,
            }
        )
        explorer.Next()
    return {
        "format": "per_face_triangles",
        "faces": faces,
        "truncated": truncated,
        "vertex_count": vertex_count,
        "triangle_count": triangle_count,
    }
