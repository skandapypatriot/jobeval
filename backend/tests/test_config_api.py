"""Configuration API tests: read shape, validation and .env persistence."""

from __future__ import annotations

import app.api.v1.config as config_api


def _create_project(client):
    return client.post("/api/v1/projects", json={"name": "ConfigProject"}).json()["id"]


def test_get_config_exposes_rates_material_and_llm(client):
    response = client.get("/api/v1/config")
    assert response.status_code == 200, response.text
    body = response.json()

    assert set(body["rates"]) >= {
        "machine",
        "labor",
        "setup",
        "tool_change",
        "programming",
        "inspection",
        "finishing",
        "deburr",
    }
    assert set(body["allowances"]) == {"x", "y", "z"}
    assert body["material"]["name"]
    assert body["material"]["density_kg_m3"] > 0
    assert "provider" in body["llm"]
    assert "currency" in body
    assert "app_version" in body


def test_put_config_persists_full_rate_section_to_env(client, tmp_path, monkeypatch):
    env_path = tmp_path / ".env"
    env_path.write_text("# isolated test env\n", encoding="utf-8")
    monkeypatch.setattr(config_api, "_env_path", lambda: env_path)

    response = client.put(
        "/api/v1/config",
        json={
            "rates": {
                "machine": 777,
                "labor": 444,
                "setup": 333,
                "tool_change": 111,
                "programming": 222,
                "inspection": 123,
                "finishing": 99,
                "deburr": 55,
            },
            "tax_percent": 18.5,
            "currency": "USD",
        },
    )
    assert response.status_code == 200, response.text

    persisted = dict(
        line.split("=", 1)
        for line in env_path.read_text(encoding="utf-8").splitlines()
        if "=" in line
    )
    assert persisted["DEFAULT_MACHINE_RATE"] == "777.0"
    assert persisted["DEFAULT_LABOR_RATE"] == "444.0"
    assert persisted["DEFAULT_SETUP_RATE"] == "333.0"
    assert persisted["DEFAULT_TOOL_CHANGE_RATE"] == "111.0"
    assert persisted["DEFAULT_PROGRAMMING_RATE"] == "222.0"
    assert persisted["DEFAULT_INSPECTION_RATE"] == "123.0"
    assert persisted["DEFAULT_FINISHING_RATE"] == "99.0"
    assert persisted["DEFAULT_DEBURR_RATE"] == "55.0"
    assert persisted["TAX_PERCENT"] == "18.5"
    assert persisted["DEFAULT_CURRENCY"] == "USD"


def test_put_config_rejects_negative_rates(client):
    response = client.put("/api/v1/config", json={"rates": {"machine": -1}})
    assert response.status_code == 422, response.text


def test_config_schema_is_available(client):
    response = client.get("/api/v1/config/schema")
    assert response.status_code == 200, response.text
    assert "properties" in response.json()
