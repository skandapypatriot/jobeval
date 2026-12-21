"""DB-backed runtime settings with env fallbacks and secret handling.

The ``settings`` table holds four sections (pricing, material, ai, advanced).
The API key is a write-only secret: it is stored in ``DATA_DIR/secrets.json``
with restrictive permissions (or read from the environment) and is never
returned by the API - only ``api_key_configured: true``.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.core.time import iso, utcnow
from app.domain.models import Setting
from app.domain.schemas import (
    AdvancedSettings,
    AiSettings,
    MaterialSettings,
    PricingSettings,
    SettingsModel,
)

SECTIONS = ("pricing", "material", "ai", "advanced")


def _secrets_path() -> Path:
    return get_settings().secrets_file


def read_secret(key: str) -> str | None:
    path = _secrets_path()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            value = data.get(key)
            if value:
                return str(value)
        except Exception:
            pass
    return None


def write_secret(key: str, value: str | None) -> None:
    path = _secrets_path()
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    if value:
        data[key] = value
    else:
        data.pop(key, None)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)  # 0600
    except OSError:
        pass


def _load_section(session: Session, key: str) -> dict:
    row = session.get(Setting, key)
    if row is None:
        return {}
    return dict(row.value or {})


def get_settings_model(session: Session) -> SettingsModel:
    pricing = PricingSettings(**_load_section(session, "pricing"))
    material = MaterialSettings(**_load_section(session, "material"))
    stored_ai = _load_section(session, "ai")
    ai = AiSettings(**stored_ai)
    advanced = AdvancedSettings(**_load_section(session, "advanced"))

    ai.api_key = None
    ai.api_key_configured = bool(
        read_secret("ai_api_key")
        or os.environ.get("NVIDIA_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
    )
    updated = session.get(Setting, "pricing")
    return SettingsModel(
        pricing=pricing,
        material=material,
        ai=ai,
        advanced=advanced,
        updated_at=iso(updated.updated_at) if updated else None,
    )


def save_settings_model(session: Session, update: dict) -> SettingsModel:
    """Apply a partial update (each present section replaces its section)."""

    for section in SECTIONS:
        if section not in update or update[section] is None:
            continue
        payload = dict(update[section])
        if section == "ai":
            api_key = payload.pop("api_key", None)
            payload.pop("api_key_configured", None)
            if api_key is not None:
                write_secret("ai_api_key", str(api_key).strip() or None)
        current = _load_section(session, section)
        current.update(payload)
        row = session.get(Setting, section)
        if row is None:
            row = Setting(key=section, value=current)
            session.add(row)
        else:
            row.value = current
            row.updated_at = utcnow()
    session.flush()
    return get_settings_model(session)


def get_ai_runtime(session: Session) -> AiSettings:
    """AI settings with the secret resolved for an actual VLM call."""

    ai = AiSettings(**_load_section(session, "ai"))
    secret = (
        read_secret("ai_api_key")
        or os.environ.get("NVIDIA_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
    )
    ai.api_key = secret
    return ai
