"""Application settings - the single source of truth.

Environment variables are prefixed with ``JOBEVAL_``. User-editable runtime
settings (pricing, material, AI, advanced) live in the database ``settings``
table (see ``app/api/routes/settings.py``); this module only carries
process-level configuration that a restart is allowed to change.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | list[str]) -> list[str]:
    if isinstance(value, list):
        return value
    text = value.strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return [str(item) for item in parsed]
    except json.JSONDecodeError:
        pass
    return [origin.strip() for origin in text.split(",") if origin.strip()]


class Settings(BaseSettings):
    """Process-level configuration loaded once from the environment."""

    model_config = SettingsConfigDict(
        env_prefix="JOBEVAL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Server -----------------------------------------------------------
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8080",
            "http://127.0.0.1:8080",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )
    debug: bool = False

    # --- Storage ----------------------------------------------------------
    data_dir: Path = Path("./data")
    max_file_size_mb: int = 100
    max_request_files: int = 20
    max_pdf_pages: int = 30

    # --- Database ---------------------------------------------------------
    database_url: str = "sqlite:///./data/jobeval.db"

    # --- Pricing defaults (initial values; DB settings table is authoritative
    # after the first save) -------------------------------------------------
    currency: str = "INR"

    # --- Fake VLM (tests / offline demos) ----------------------------------
    # Read from the bare FAKE_VLM name (no prefix) as documented in the runbook.
    fake_vlm: bool = Field(default_factory=lambda: _env_flag("FAKE_VLM"))

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return _parse_origins(value)
        return value

    # --- Derived paths ------------------------------------------------------
    @property
    def blobs_dir(self) -> Path:
        return self.data_dir / "blobs"

    @property
    def pages_cache_dir(self) -> Path:
        return self.data_dir / "cache" / "pages"

    @property
    def secrets_file(self) -> Path:
        return self.data_dir / "secrets.json"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.blobs_dir.mkdir(parents=True, exist_ok=True)
        self.pages_cache_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached process settings.

    Long-running services must snapshot values per run (see the orchestrator)
    so a config change does not mutate an in-flight run.
    """

    return Settings()
