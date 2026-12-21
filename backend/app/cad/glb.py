"""Small, dependency-light binary glTF writer used as a deterministic fallback.

The normal export path uses trimesh (and Draco when available).  This writer
keeps the converter usable without trimesh and guarantees an indexed triangle
primitive, which is the minimum required by JobEval's model endpoint.
"""

from __future__ import annotations

import json
import struct
from typing import Any

import numpy as np

GLB_MAGIC = b"glTF"
GLB_VERSION = 2
_JSON_CHUNK = 0x4E4F534A
_BIN_CHUNK = 0x004E4942


class InvalidGlb(ValueError):
    """Raised when bytes do not contain a structurally valid GLB 2.0 file."""


def _pad4(length: int) -> int:
    return (-length) % 4


def _vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    normals = np.zeros_like(vertices, dtype=np.float32)
    triangles = vertices[faces]
    face_normals = np.cross(
        triangles[:, 1] - triangles[:, 0],
        triangles[:, 2] - triangles[:, 0],
    )
    for column in range(3):
        np.add.at(normals, faces[:, column], face_normals)
    lengths = np.linalg.norm(normals, axis=1)
    valid = lengths > 1e-12
    normals[valid] /= lengths[valid, None]
    normals[~valid] = np.asarray((0.0, 0.0, 1.0), dtype=np.float32)
    return normals.astype(np.float32, copy=False)


def write_indexed_glb(
    vertices: Any,
    faces: Any,
    *,
    name: str = "JobEval CAD model",
    generator: str = "JobEval CAD converter",
    extras: dict[str, Any] | None = None,
) -> bytes:
    """Serialize an indexed triangle mesh as a self-contained binary glTF."""

    vertex_array = np.ascontiguousarray(np.asarray(vertices, dtype=np.float32))
    face_array = np.ascontiguousarray(np.asarray(faces, dtype=np.uint32))
    if vertex_array.ndim != 2 or vertex_array.shape[1] != 3:
        raise ValueError("vertices must have shape (n, 3)")
    if face_array.ndim != 2 or face_array.shape[1] != 3:
        raise ValueError("faces must have shape (n, 3)")
    if not len(vertex_array) or not len(face_array):
        raise ValueError("a GLB mesh needs at least one vertex and one triangle")
    if int(face_array.max(initial=0)) >= len(vertex_array):
        raise ValueError("a face references a missing vertex")

    normal_array = _vertex_normals(vertex_array, face_array)
    position_bytes = vertex_array.astype("<f4", copy=False).tobytes()
    normal_bytes = normal_array.astype("<f4", copy=False).tobytes()
    index_bytes = face_array.astype("<u4", copy=False).tobytes()

    position_offset = 0
    normal_offset = position_offset + len(position_bytes)
    index_offset = normal_offset + len(normal_bytes)
    # All component sizes are multiples of four, so these views are aligned.
    binary = position_bytes + normal_bytes + index_bytes

    minimum = vertex_array.min(axis=0).astype(float).tolist()
    maximum = vertex_array.max(axis=0).astype(float).tolist()
    mesh: dict[str, Any] = {
        "name": name,
        "primitives": [
            {
                "attributes": {"POSITION": 0, "NORMAL": 1},
                "indices": 2,
                "material": 0,
                "mode": 4,
            }
        ],
    }
    if extras:
        mesh["extras"] = extras

    document: dict[str, Any] = {
        "asset": {"version": "2.0", "generator": generator},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [mesh],
        "materials": [
            {
                "name": "JobEval default",
                "doubleSided": True,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.72, 0.76, 0.82, 1.0],
                    "metallicFactor": 0.1,
                    "roughnessFactor": 0.65,
                },
            }
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": len(vertex_array),
                "type": "VEC3",
                "min": minimum,
                "max": maximum,
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": len(vertex_array),
                "type": "VEC3",
            },
            {
                "bufferView": 2,
                "componentType": 5125,
                "count": len(face_array),
                "type": "SCALAR",
                "min": [0],
                "max": [len(vertex_array) - 1],
            },
        ],
        "bufferViews": [
            {
                "buffer": 0,
                "byteOffset": position_offset,
                "byteLength": len(position_bytes),
                "target": 34962,
            },
            {
                "buffer": 0,
                "byteOffset": normal_offset,
                "byteLength": len(normal_bytes),
                "target": 34962,
            },
            {
                "buffer": 0,
                "byteOffset": index_offset,
                "byteLength": len(index_bytes),
                "target": 34963,
            },
        ],
        "buffers": [{"byteLength": len(binary)}],
    }

    json_bytes = json.dumps(
        document,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    json_bytes += b" " * _pad4(len(json_bytes))
    binary += b"\x00" * _pad4(len(binary))

    total_length = 12 + 8 + len(json_bytes) + 8 + len(binary)
    return b"".join(
        (
            struct.pack("<4sII", GLB_MAGIC, GLB_VERSION, total_length),
            struct.pack("<II", len(json_bytes), _JSON_CHUNK),
            json_bytes,
            struct.pack("<II", len(binary), _BIN_CHUNK),
            binary,
        )
    )


def validate_glb(data: bytes) -> dict[str, Any]:
    """Validate the GLB container and return its JSON document."""

    if len(data) < 20:
        raise InvalidGlb("the GLB payload is too short")
    magic, version, total_length = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC or version != GLB_VERSION:
        raise InvalidGlb("the GLB magic or version is invalid")
    if total_length != len(data):
        raise InvalidGlb("the GLB declared length does not match the payload")

    json_length, json_type = struct.unpack_from("<II", data, 12)
    if json_type != _JSON_CHUNK or 20 + json_length > len(data):
        raise InvalidGlb("the GLB JSON chunk is invalid")
    try:
        document = json.loads(data[20 : 20 + json_length].decode("utf-8").rstrip(" \x00"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidGlb("the GLB JSON chunk cannot be decoded") from exc
    if document.get("asset", {}).get("version") != "2.0":
        raise InvalidGlb("the glTF asset version is not 2.0")
    return document
