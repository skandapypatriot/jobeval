"""Focused metrology tests for B-Rep solids and indexed triangle meshes."""

from __future__ import annotations

import json

import pytest
from OCP.BRep import BRep_Builder
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.TopoDS import TopoDS_Compound

from app.analysis.cad import geometry as cad_geometry
from app.geometry.metrics import (
    InvalidMesh,
    InvalidUnitConversion,
    extract_mesh_metrics,
    extract_shape_metrics,
)

CUBE_VERTICES = [
    (0.0, 0.0, 0.0),
    (10.0, 0.0, 0.0),
    (10.0, 10.0, 0.0),
    (0.0, 10.0, 0.0),
    (0.0, 0.0, 10.0),
    (10.0, 0.0, 10.0),
    (10.0, 10.0, 10.0),
    (0.0, 10.0, 10.0),
]
CUBE_FACES = [
    (0, 2, 1),
    (0, 3, 2),
    (4, 5, 6),
    (4, 6, 7),
    (0, 1, 5),
    (0, 5, 4),
    (1, 2, 6),
    (1, 6, 5),
    (2, 3, 7),
    (2, 7, 6),
    (3, 0, 4),
    (3, 4, 7),
]


def test_extract_shape_metrics_exact_box_values():
    shape = BRepPrimAPI_MakeBox(10.0, 20.0, 30.0).Shape()

    result = extract_shape_metrics(shape)

    assert result["bbox_mm"] == {"x": 10.0, "y": 20.0, "z": 30.0}
    assert result["bbox_in"]["x"] == pytest.approx(10.0 / 25.4)
    assert result["bbox_min_mm"] == {"x": 0.0, "y": 0.0, "z": 0.0}
    assert result["bbox_max_mm"] == {"x": 10.0, "y": 20.0, "z": 30.0}
    assert result["volume_cm3"] == pytest.approx(6.0)
    assert result["surface_area_cm2"] == pytest.approx(22.0)
    assert result["center_of_mass_mm"] == {"x": 5.0, "y": 10.0, "z": 15.0}
    assert result["source_type"] == "brep"
    assert result["solid_count"] == 1
    assert result["volume_available"] is True
    assert json.dumps(result)


def test_shape_metrics_apply_length_area_and_volume_conversion():
    shape = BRepPrimAPI_MakeBox(10.0, 20.0, 30.0).Shape()

    result = extract_shape_metrics(shape, source_type="brep", conversion_factor=25.4)

    assert result["bbox_mm"] == {"x": 254.0, "y": 508.0, "z": 762.0}
    assert result["bbox_in"] == {"x": 10.0, "y": 20.0, "z": 30.0}
    assert result["volume_cm3"] == pytest.approx(6.0 * 25.4**3)
    assert result["surface_area_cm2"] == pytest.approx(22.0 * 25.4**2)
    assert result["center_of_mass_mm"] == {"x": 127.0, "y": 254.0, "z": 381.0}
    assert result["units"]["conversion_factor_to_mm"] == 25.4


def test_bbox_falls_back_to_add_when_optimal_is_unavailable(monkeypatch):
    def unsupported(*_args, **_kwargs):
        raise RuntimeError("AddOptimal is unavailable in this OCP build")

    monkeypatch.setattr(cad_geometry.BRepBndLib, "AddOptimal_s", unsupported)
    shape = BRepPrimAPI_MakeBox(10.0, 20.0, 30.0).Shape()

    low, high = cad_geometry.bbox_of(shape)

    assert low["x"] == pytest.approx(0.0, abs=1e-6)
    assert low["y"] == pytest.approx(0.0, abs=1e-6)
    assert low["z"] == pytest.approx(0.0, abs=1e-6)
    assert high["x"] == pytest.approx(10.0, abs=1e-6)
    assert high["y"] == pytest.approx(20.0, abs=1e-6)
    assert high["z"] == pytest.approx(30.0, abs=1e-6)


def test_compound_solids_are_measured_as_an_aggregate():
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    builder.Add(compound, BRepPrimAPI_MakeBox(10.0, 20.0, 30.0).Shape())
    builder.Add(compound, BRepPrimAPI_MakeBox(10.0, 20.0, 30.0).Shape())

    result = extract_shape_metrics(compound)

    assert result["solid_count"] == 2
    assert result["bbox_mm"] == {"x": 10.0, "y": 20.0, "z": 30.0}
    assert result["volume_cm3"] == pytest.approx(12.0)
    assert result["surface_area_cm2"] == pytest.approx(44.0)


def test_mesh_metrics_calculate_watertight_volume_area_and_centroid():
    result = extract_mesh_metrics(CUBE_VERTICES, CUBE_FACES)

    assert result["bbox_mm"] == {"x": 10.0, "y": 10.0, "z": 10.0}
    assert result["volume_cm3"] == pytest.approx(1.0)
    assert result["surface_area_cm2"] == pytest.approx(6.0)
    assert result["center_of_mass_mm"] == {"x": 5.0, "y": 5.0, "z": 5.0}
    assert result["watertight"] is True
    assert result["volume_available"] is True
    assert result["mesh_component_count"] == 1
    assert result["mesh_issues"] == []


def test_mesh_volume_is_stable_for_geometry_far_from_the_origin():
    offset = 1_000_000_000.0
    vertices = [(x + offset, y + offset, z + offset) for x, y, z in CUBE_VERTICES]

    result = extract_mesh_metrics(vertices, CUBE_FACES)

    assert result["volume_cm3"] == pytest.approx(1.0)
    assert result["center_of_mass_mm"] == {
        "x": offset + 5.0,
        "y": offset + 5.0,
        "z": offset + 5.0,
    }


def test_open_and_non_manifold_meshes_return_structured_unavailable_volume():
    open_result = extract_mesh_metrics(CUBE_VERTICES, CUBE_FACES[:-1])
    assert open_result["watertight"] is False
    assert open_result["volume_available"] is False
    assert open_result["volume_cm3"] == 0.0
    assert any(issue["code"] == "OPEN_BOUNDARY" for issue in open_result["mesh_issues"])

    non_manifold_result = extract_mesh_metrics(
        [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)],
        [(0, 1, 2), (0, 1, 3), (0, 1, 4)],
    )
    assert non_manifold_result["watertight"] is False
    assert non_manifold_result["non_manifold_edge_count"] == 1
    assert non_manifold_result["volume_available"] is False
    assert any(
        issue["code"] == "NON_MANIFOLD_EDGES" for issue in non_manifold_result["mesh_issues"]
    )


def test_invalid_conversion_and_mesh_indices_raise_typed_errors():
    with pytest.raises(InvalidUnitConversion):
        extract_shape_metrics(BRepPrimAPI_MakeBox(1.0, 1.0, 1.0).Shape(), conversion_factor=0)
    with pytest.raises(InvalidUnitConversion):
        extract_mesh_metrics(CUBE_VERTICES, CUBE_FACES, conversion_factor=-1.0)
    with pytest.raises(InvalidMesh):
        extract_mesh_metrics(CUBE_VERTICES, [(0, 1, 99)])


def test_zero_dimensions_are_valid_but_reversed_bounds_are_typed_errors():
    assert cad_geometry.size_of(
        {"x": 2.0, "y": 3.0, "z": 4.0},
        {"x": 2.0, "y": 3.0, "z": 4.0},
    ) == {"x": 0.0, "y": 0.0, "z": 0.0}
    with pytest.raises(cad_geometry.InvalidGeometry):
        cad_geometry.size_of(
            {"x": 2.0, "y": 3.0, "z": 4.0},
            {"x": 1.0, "y": 3.0, "z": 4.0},
        )


def test_ocp_unavailable_is_reported_clearly(monkeypatch):
    monkeypatch.setattr(cad_geometry, "_OCP_IMPORT_ERROR", ImportError("missing OCP"))

    with pytest.raises(cad_geometry.OcpUnavailable, match="OCP is required"):
        cad_geometry.bbox_of(BRepPrimAPI_MakeBox(1.0, 1.0, 1.0).Shape())
