"""Regression: PDF-only must produce a quote + drawing analysis (§12.1, §1.7)."""

from __future__ import annotations


def _up(client, sample_files, name):
    return client.post(
        "/api/v1/intake",
        files=[
            (
                "files",
                (
                    sample_files["vector_pdf"].name,
                    sample_files["vector_pdf"].read_bytes(),
                    "application/pdf",
                ),
            )
        ],
        data={"name": name},
    )


def test_pdf_only_draws_vlm_on_vector_pdf(client, sample_files, wait_for_run):
    """A vector PDF WITH embedded text is sent to the VLM under auto policy."""
    response = _up(client, sample_files, "vlm-regression")
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]
    final = wait_for_run(run_id)
    assert final["status"] in {"completed", "partial"}, final

    project_id = response.json()["project_id"]
    ws = client.get(f"/api/v1/projects/{project_id}/workspace").json()
    drawing = ws["drawing"]
    assert drawing["page_count"] >= 1
    assert ws["estimate"]["total"] is not None
    assert ws["estimate"]["basis"] == "drawing"
    assert ws["confidence"]["score"] > 0


def test_inch_pdf_units_native(client, sample_files, wait_for_run):
    response = client.post(
        "/api/v1/intake",
        files=[
            (
                "files",
                (
                    sample_files["inch_pdf"].name,
                    sample_files["inch_pdf"].read_bytes(),
                    "application/pdf",
                ),
            )
        ],
        data={"name": "inch-pdf"},
    )
    assert response.status_code == 202
    run_id = response.json()["run_id"]
    wait_for_run(run_id)
    project_id = response.json()["project_id"]
    ws = client.get(f"/api/v1/projects/{project_id}/workspace").json()
    drawing = ws["drawing"]
    assert drawing["units"] == "inch", drawing["units"]
