"""Pytest fixtures: temp DB, temp data dir, TestClient, sample files."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("FAKE_VLM", "1")


@pytest.fixture(scope="session")
def sample_files(tmp_path_factory) -> dict[str, Path]:
    from tests import fixtures as fx

    root = tmp_path_factory.mktemp("samples")
    return {
        "vector_pdf": fx.make_vector_pdf(root / "drawing_vector.pdf"),
        "inch_pdf": fx.make_inch_pdf(root / "drawing_inch.pdf"),
        "scanned_pdf": fx.make_scanned_pdf(root / "drawing_scanned.pdf"),
        "broken_pdf": fx.make_broken_pdf(root / "drawing_broken.pdf"),
        "dxf": fx.make_dxf(root / "part.dxf"),
        "step": fx.make_step(root / "bracket.step"),
    }


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """A TestClient bound to a fresh temp database and data dir."""

    from fastapi.testclient import TestClient

    monkeypatch.setenv("JOBEVAL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv(
        "JOBEVAL_DATABASE_URL", f"sqlite:///{(tmp_path / 'data' / 'test.db').as_posix()}"
    )
    monkeypatch.setenv("FAKE_VLM", "1")

    import app.core.db as db_module
    import app.core.settings as settings_module

    db_module.reset_engine()
    settings_module.get_settings.cache_clear()

    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    db_module.reset_engine()
    settings_module.get_settings.cache_clear()


@pytest.fixture()
def wait_for_run(client):
    """Poll a run until it reaches a terminal state (or times out)."""

    def _wait(run_id: str, timeout: float = 120.0) -> dict:
        import time

        deadline = time.time() + timeout
        last = {}
        while time.time() < deadline:
            response = client.get(f"/api/v1/runs/{run_id}")
            assert response.status_code == 200, response.text
            last = response.json()
            if last["status"] in {"completed", "partial", "failed", "cancelled"}:
                return last
            time.sleep(0.2)
        raise AssertionError(f"Run did not finish in time; last={last}")

    return _wait
