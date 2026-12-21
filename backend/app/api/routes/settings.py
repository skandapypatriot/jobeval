"""Settings: GET/PUT with partial update; secrets never returned."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSession
from app.domain.schemas import SettingsModel, SettingsUpdate
from app.domain.settings_store import get_settings_model, save_settings_model

router = APIRouter()


@router.get("/settings", response_model=SettingsModel)
def read_settings(session: DbSession) -> SettingsModel:
    return get_settings_model(session)


@router.put("/settings", response_model=SettingsModel)
def update_settings(update: SettingsUpdate, session: DbSession) -> SettingsModel:
    payload = update.model_dump(mode="json", exclude_none=False)
    payload = {key: value for key, value in payload.items() if value is not None}
    # ai section: keep api_key even though the model has it write-only
    if update.ai is not None:
        payload["ai"] = update.ai.model_dump(mode="json")
        payload["ai"].pop("api_key_configured", None)
    return save_settings_model(session, payload)


@router.get("/settings/schema")
def settings_schema() -> dict:
    return {
        "schema_version": 1,
        "sections": {
            "pricing": {
                "rates": [
                    "machine",
                    "labor",
                    "setup",
                    "tool_change",
                    "programming",
                    "inspection",
                    "finishing",
                    "deburr",
                ],
                "percents": [
                    "overhead_percent",
                    "margin_percent",
                    "contingency_percent",
                    "tax_percent",
                ],
            },
            "material": ["name", "density_kg_m3", "price_per_kg", "allowances_mm"],
            "ai": [
                "provider",
                "model",
                "base_url",
                "api_key (write-only)",
                "timeout_s",
                "max_retries",
                "vlm_policy",
                "max_pages",
                "page_dpi",
                "max_concurrency",
            ],
            "advanced": [
                "display_units",
                "min_feature_confidence",
                "mesh_deflection",
                "mesh_angle",
                "log_verbosity",
            ],
        },
    }
