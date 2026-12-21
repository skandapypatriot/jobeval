"""Focused tests for CAD intake, GLB conversion, and model delivery."""

from __future__ import annotations

import io
import struct
import zipfile
from pathlib import Path

import numpy as np

from app.cad.converter import convert_to_glb
from app.cad.glb import validate_glb, write_indexed_glb
from app.domain.enums import AssetKind
from app.storage.files import classify, extract_archive


def _binary_stl() -> bytes:
    """Create one deterministic, valid binary-STL triangle."""

    vertices = ((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (0.0, 10.0, 0.0))
    normal = (0.0, 0.0, 1.0)
    triangle = struct.pack(
        "<12fH",
        *normal,
        *vertices[0],
        *vertices[1],
        *vertices[2],
        0,
    )
    return b"JobEval test STL".ljust(80, b"\x00") + struct.pack("<I", 1) + triangle


def test_intake_accepts_step_iges_and_pdf_extensions() -> None:
    step = classify("part.step", b"ISO-10303-21;\nHEADER;\n")
    iges = classify("part.iges", b"S      1")
    igs = classify("part.igs", b"not-sniffable")
    pdf = classify("drawing.pdf", b"%PDF-1.7\n")

    assert step is not None and step.kind == AssetKind.CAD_STEP
    assert step.extension == "step" and step.mime == "application/step"
    assert iges is not None and iges.kind == AssetKind.CAD_STEP
    assert iges.extension == "iges" and iges.mime == "model/iges"
    assert igs is not None and igs.kind == AssetKind.CAD_STEP
    assert igs.extension == "igs" and igs.mime == "model/iges"
    assert pdf is not None and pdf.kind == AssetKind.DRAWING_PDF
    assert pdf.extension == "pdf" and pdf.mime == "application/pdf"


def test_zip_extraction_accepts_new_cad_extensions() -> None:
    archive_bytes = io.BytesIO()
    with zipfile.ZipFile(archive_bytes, "w") as archive:
        archive.writestr("part.iges", b"S      1")
        archive.writestr("part.igs", b"S      1")
        archive.writestr("part.step", b"ISO-10303-21;\n")

    files, ignored = extract_archive(archive_bytes.getvalue())

    assert ignored == []
    assert {item.extension for item in files} == {"iges", "igs", "step"}
    assert all(item.kind == AssetKind.CAD_STEP for item in files)


def test_indexed_glb_has_valid_magic_header_and_json() -> None:
    vertices = np.asarray(((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), dtype=np.float32)
    faces = np.asarray(((0, 1, 2),), dtype=np.uint32)

    first = write_indexed_glb(vertices, faces)
    second = write_indexed_glb(vertices, faces)

    assert first == second  # deterministic fallback
    assert first[:4] == b"glTF"
    version, total_length = struct.unpack_from("<II", first, 4)
    assert version == 2
    assert total_length == len(first)
    document = validate_glb(first)
    primitive = document["meshes"][0]["primitives"][0]
    assert primitive["mode"] == 4
    assert primitive["indices"] == 2
    assert document["accessors"][2]["type"] == "SCALAR"


def test_stl_conversion_emits_valid_glb(tmp_path: Path) -> None:
    source = tmp_path / "triangle.stl"
    source.write_bytes(_binary_stl())
    target = tmp_path / "triangle.glb"

    result = convert_to_glb(source, target, source_format="stl")
    data = target.read_bytes()

    assert result.byte_size == len(data)
    assert data[:4] == b"glTF"
    assert struct.unpack_from("<I", data, 4)[0] == 2
    assert struct.unpack_from("<I", data, 8)[0] == len(data)
    document = validate_glb(data)
    assert document["meshes"]


def test_step_and_iges_are_imported_by_ocp(tmp_path: Path, sample_files) -> None:
    step_target = tmp_path / "bracket.glb"
    step_result = convert_to_glb(sample_files["step"], step_target)
    assert step_result.source_format == "step"
    assert validate_glb(step_target.read_bytes())["meshes"]

    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.IGESControl import IGESControl_Writer

    iges_source = tmp_path / "box.igs"
    writer = IGESControl_Writer()
    assert writer.AddShape(BRepPrimAPI_MakeBox(10.0, 20.0, 30.0).Shape())
    assert writer.Write(str(iges_source))
    iges_target = tmp_path / "box.glb"
    iges_result = convert_to_glb(iges_source, iges_target)
    assert iges_result.source_format == "iges"
    assert validate_glb(iges_target.read_bytes())["meshes"]


def test_model_route_serves_cached_glb_with_validators(
    client, wait_for_run, tmp_path: Path
) -> None:
    response = client.post(
        "/api/v1/intake",
        files=[("files", ("triangle.stl", _binary_stl(), "model/stl"))],
        data={"name": "stl-model-route"},
    )
    assert response.status_code == 202, response.text
    body = response.json()
    final = wait_for_run(body["run_id"])
    assert final["status"] in {"completed", "partial"}, final

    project_id = body["project_id"]
    workspace = client.get(f"/api/v1/projects/{project_id}/workspace").json()
    assert workspace["cad"]["glb_url"] == f"/api/projects/{project_id}/model.glb"
    assert workspace["cad"]["geometry"]["source_type"] == "mesh"
    assert workspace["cad"]["geometry"]["bbox_min_mm"]["x"] == 0.0
    assert workspace["cad"]["geometry"]["bbox_max_mm"]["x"] == 10.0

    # Remove the analysis-stage artifact to exercise the route's on-demand path.
    model_root = tmp_path / "data" / "cache" / "models"
    for cached_model in model_root.rglob("*.glb"):
        cached_model.unlink()

    model = client.get(f"/api/projects/{project_id}/model.glb")
    assert model.status_code == 200, model.text
    assert model.content[:4] == b"glTF"
    assert model.headers["content-type"] == "model/gltf-binary"
    etag = model.headers["etag"]
    assert etag.startswith('"') and not etag.startswith("W/")
    assert model.headers["last-modified"]
    assert "max-age=" in model.headers["cache-control"]
    cors = client.get(
        f"/api/projects/{project_id}/model.glb",
        headers={"Origin": "http://localhost:45679"},
    )
    assert cors.status_code == 200
    assert cors.headers.get("access-control-allow-origin") in {
        "http://localhost:45679",
        "*",
    }

    cached = client.get(
        f"/api/projects/{project_id}/model.glb",
        headers={"If-None-Match": etag},
    )
    assert cached.status_code == 304
    assert cached.headers["etag"] == etag

    head = client.head(f"/api/projects/{project_id}/model.glb")
    assert head.status_code == 200
    assert head.content == b""
    assert head.headers["content-type"] == "model/gltf-binary"
    assert head.headers["etag"] == etag

    versioned = client.get(f"/api/v1/projects/{project_id}/model.glb")
    assert versioned.status_code == 200
    assert versioned.content[:4] == b"glTF"
