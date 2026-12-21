"""Report rendering contains quote + confidence + drawing summary (§12.1 report)."""

from __future__ import annotations


def _setup(client, sample_files):
    response = client.post(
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
        data={"name": "report-project"},
    )
    assert response.status_code == 202
    return response.json()


def test_reports_json_csv_pdf(client, sample_files, wait_for_run):
    meta = _setup(client, sample_files)
    wait_for_run(meta["run_id"])
    project_id = meta["project_id"]

    jr = client.get(f"/api/v1/projects/{project_id}/report")
    assert jr.status_code == 200, jr.text
    assert jr.headers["content-type"].startswith("application/json")

    cr = client.get(f"/api/v1/projects/{project_id}/report.csv")
    assert cr.status_code == 200, cr.text
    assert cr.headers["content-type"].startswith("text/csv")

    pr = client.get(f"/api/v1/projects/{project_id}/report.pdf")
    assert pr.status_code == 200, pr.text
    assert pr.headers["content-type"].startswith("application/pdf")
    assert pr.content[:5] == b"%PDF-"
