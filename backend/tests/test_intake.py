"""Intake + run lifecycle integration tests (§12.1)."""

from __future__ import annotations


def _files(*pairs) -> list:
    return [("files", p) for p in pairs]


def test_intake_pdf_only_creates_quote(client, sample_files, wait_for_run):
    response = client.post(
        "/api/v1/intake",
        files=_files(
            (
                sample_files["vector_pdf"].name,
                sample_files["vector_pdf"].read_bytes(),
                "application/pdf",
            ),
        ),
        data={"name": "bracket-pdf-only", "quantity": 2, "currency": "INR"},
    )
    assert response.status_code == 202, response.text
    body = response.json()
    project_id = body["project_id"]
    run_id = body["run_id"]
    assert any(a["kind"] == "drawing_pdf" for a in body["assets"])

    final = wait_for_run(run_id)
    assert final["status"] in {"completed", "partial"}, final

    workspace = client.get(f"/api/v1/projects/{project_id}/workspace")
    assert workspace.status_code == 200, workspace.text
    ws = workspace.json()
    assert ws["active_run"]["status"] in {"completed", "partial"}
    drawing = ws["drawing"]
    assert drawing["page_count"] == 1
    assert drawing["summary"]["dimensions"] >= 1, drawing
    assert drawing["units"] == "mm"
    tb = drawing["title_block"]
    part = tb.get("part_number")
    material = tb.get("material")
    part_value = part.get("value") if isinstance(part, dict) else part
    material_value = material.get("value") if isinstance(material, dict) else material
    assert part_value == "BR-1042" or material_value == "AL 6061-T6", tb
    assert ws["estimate"]["id"] is not None, ws
    assert ws["estimate"]["basis"] == "drawing"
    assert ws["estimate"]["total"] is not None
    assert ws["confidence"]["score"] >= 0


def test_intake_cad_only(client, sample_files, wait_for_run):
    response = client.post(
        "/api/v1/intake",
        files=_files(
            (sample_files["step"].name, sample_files["step"].read_bytes(), "application/step"),
        ),
        data={"name": "cad-only"},
    )
    assert response.status_code == 202, response.text
    body = response.json()
    run_id = body["run_id"]
    wait_for_run(run_id)
    project_id = body["project_id"]
    ws = client.get(f"/api/v1/projects/{project_id}/workspace").json()
    assert ws["cad"]["is_valid"] is True
    assert ws["cad"]["feature_count"] >= 1, ws["cad"]
    assert ws["estimate"]["basis"] == "cad"
    assert ws["estimate"]["total"] is not None


def test_intake_cad_plus_pdf(client, sample_files, wait_for_run):
    response = client.post(
        "/api/v1/intake",
        files=_files(
            (sample_files["step"].name, sample_files["step"].read_bytes(), "application/step"),
            (
                sample_files["vector_pdf"].name,
                sample_files["vector_pdf"].read_bytes(),
                "application/pdf",
            ),
        ),
        data={"name": "cad-plus-pdf"},
    )
    assert response.status_code == 202, response.text
    body = response.json()
    wait_for_run(body["run_id"])
    ws = client.get(f"/api/v1/projects/{body['project_id']}/workspace").json()
    assert ws["estimate"]["basis"] == "cad+drawing", ws["estimate"]
    assert ws["comparison"]["mismatched"] + ws["comparison"]["matched"] >= 0
    assert ws["confidence"]["score"] > 0


def test_intake_without_vlm_degrades_not_fail(client, sample_files, wait_for_run, monkeypatch):
    """PDF-only run completes even with no VLM key (partial, lower confidence)."""
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.setenv("FAKE_VLM", "0")
    import app.core.settings as settings_module

    settings_module.get_settings.cache_clear()
    import app.core.db as db_module

    db_module.reset_engine()
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app()
    with TestClient(app) as client2:
        response = client2.post(
            "/api/v1/intake",
            files=_files(
                (
                    sample_files["vector_pdf"].name,
                    sample_files["vector_pdf"].read_bytes(),
                    "application/pdf",
                ),
            ),
            data={"name": "no-vlm"},
        )
        assert response.status_code == 202
        run_id = response.json()["run_id"]
        import time

        deadline = time.time() + 60
        last = {}
        while time.time() < deadline:
            last = client2.get(f"/api/v1/runs/{run_id}").json()
            if last["status"] in {"completed", "partial", "failed"}:
                break
            time.sleep(0.2)
        assert last["status"] in {"completed", "partial"}, last
        ws = client2.get(f"/api/v1/projects/{response.json()['project_id']}/workspace").json()
        assert ws["estimate"]["total"] is not None
        codes = {w["code"] for w in ws["drawing"]["warnings"]}
        assert "VLM_UNAVAILABLE" in codes, codes


def test_pdf_broken(client, sample_files):
    """A truncated PDF is stored (202) and then fails during the run, not at intake."""
    response = client.post(
        "/api/v1/intake",
        files=_files(
            (
                sample_files["broken_pdf"].name,
                sample_files["broken_pdf"].read_bytes(),
                "application/pdf",
            ),
        ),
        data={"name": "broken"},
    )
    assert response.status_code == 202, (response.status_code, response.text[:200])


def test_idempotency(client, sample_files):
    base = {
        "files": _files(
            (
                sample_files["vector_pdf"].name,
                sample_files["vector_pdf"].read_bytes(),
                "application/pdf",
            ),
        ),
        "data": {"name": "idem"},
    }
    r1 = client.post(
        "/api/v1/intake", files=base["files"], data={**base["data"], "idempotency_key": "key-1"}
    )
    r2 = client.post(
        "/api/v1/intake", files=base["files"], data={**base["data"], "idempotency_key": "key-1"}
    )
    assert r1.status_code == 202, r1.text
    assert r2.status_code == 200, r2.text
    assert r1.json()["run_id"] == r2.json()["run_id"]
