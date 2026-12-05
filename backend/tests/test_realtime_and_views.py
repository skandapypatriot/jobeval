"""WebSocket and file-view endpoint tests."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.models.jobeval import AnalysisJob, ProjectAnalysis
from tests.helpers import write_step_block_with_hole


def _create_project(client):
    return client.post("/api/v1/projects", json={"name": "SocketProject"}).json()["id"]


def test_websocket_connects_and_answers_ping(client):
    project_id = _create_project(client)

    with client.websocket_connect(f"/api/v1/ws/{project_id}") as websocket:
        connected = websocket.receive_json()
        assert connected == {"type": "connected", "project_id": project_id}

        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_websocket_rejects_unknown_project(client):
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/api/v1/ws/{uuid.uuid4()}") as websocket:
            websocket.receive_json()
    assert exc_info.value.code == 4004


def test_file_view_and_download_return_the_uploaded_bytes(client, tmp_path):
    project_id = _create_project(client)
    step_path = tmp_path / "part.stp"
    write_step_block_with_hole(step_path)
    with step_path.open("rb") as stream:
        upload = client.post(
            f"/api/v1/projects/{project_id}/files",
            files={"file": ("part.stp", stream, "application/step")},
        )
    assert upload.status_code == 201, upload.text
    file_id = upload.json()["id"]
    expected = step_path.read_bytes()

    view = client.get(f"/api/v1/projects/{project_id}/files/{file_id}/view")
    assert view.status_code == 200, view.text
    assert view.content == expected

    download = client.get(f"/api/v1/files/{file_id}/download")
    assert download.status_code == 200, download.text
    assert download.content == expected


def test_second_analysis_request_is_rejected_while_one_is_running(
    client, db_session, tmp_path
):
    project_id = _create_project(client)
    step_path = tmp_path / "part.stp"
    write_step_block_with_hole(step_path)
    with step_path.open("rb") as stream:
        upload = client.post(
            f"/api/v1/projects/{project_id}/files",
            files={"file": ("part.stp", stream, "application/step")},
        )
    assert upload.status_code == 201, upload.text

    running = AnalysisJob(
        id=str(uuid.uuid4()),
        project_id=project_id,
        file_id=upload.json()["id"],
        kind="cad_analysis",
        status="running",
        stage="analyzing",
        progress=0.5,
    )
    db_session.add(running)
    db_session.commit()

    response = client.post(
        f"/api/v1/projects/{project_id}/analysis",
        json={"file_id": upload.json()["id"]},
    )
    assert response.status_code in {200, 202}, response.text
    body = response.json()
    assert body["already_running"] is True
    assert body["job_id"] == running.id
    assert body["status"] == "running"


def _insert_analysis(db_session, project_id, data):
    analysis = ProjectAnalysis(
        id=str(uuid.uuid4()),
        project_id=project_id,
        data=data,
    )
    db_session.add(analysis)
    db_session.commit()
    return analysis


def test_model_mesh_endpoint_flattens_face_counts(client, db_session):
    project_id = _create_project(client)
    _insert_analysis(
        db_session,
        project_id,
        {
            "faces": [
                {
                    "face_id": "f1",
                    "mesh": {
                        "vertices": [
                            {"x": 0, "y": 0, "z": 0},
                            {"x": 1, "y": 0, "z": 0},
                            {"x": 0, "y": 1, "z": 0},
                        ],
                        "triangles": [[0, 1, 2]],
                    },
                }
            ],
            "mesh": {"format": "per_face_triangles"},
        },
    )

    response = client.get(f"/api/v1/projects/{project_id}/model/mesh")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["format"] == "per_face_triangles"
    assert body["face_count"] == 1
    assert body["vertex_count"] == 3
    assert body["triangle_count"] == 1


def test_model_screenshots_endpoint_handles_empty_mesh(client, db_session):
    project_id = _create_project(client)
    _insert_analysis(db_session, project_id, {"faces": []})

    response = client.get(f"/api/v1/projects/{project_id}/model/screenshots")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 0
    assert body["items"] == []


def test_model_mesh_requires_analysis(client):
    project_id = _create_project(client)
    response = client.get(f"/api/v1/projects/{project_id}/model/mesh")
    assert response.status_code == 404, response.text
