"""Configuration API for frontend control over server settings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_settings, reset_settings_cache
from app.websockets.manager import manager

router = APIRouter(prefix="/config", tags=["Configuration"])


class RateConfig(BaseModel):
    machine: float = Field(default=600.0, ge=0)
    labor: float = Field(default=400.0, ge=0)
    setup: float = Field(default=500.0, ge=0)
    tool_change: float = Field(default=150.0, ge=0)
    programming: float = Field(default=300.0, ge=0)
    inspection: float = Field(default=200.0, ge=0)
    finishing: float = Field(default=250.0, ge=0)
    deburr: float = Field(default=100.0, ge=0)


class AllowanceConfig(BaseModel):
    x: float = Field(default=2.0, ge=0)
    y: float = Field(default=2.0, ge=0)
    z: float = Field(default=2.0, ge=0)


class MaterialConfig(BaseModel):
    name: str = "Aluminum 6061"
    density_kg_m3: float = Field(default=2700.0, gt=0)
    price_per_kg: float = Field(default=0.0, ge=0)
    price_basis: str = "kg"


class LLMConfig(BaseModel):
    provider: str = "nvidia_nim"
    model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    base_url: str = "https://integrate.api.nvidia.com/v1"
    api_key: str | None = None
    timeout: int = 60


class ConfigUpdate(BaseModel):
    rates: RateConfig | None = None
    allowances: AllowanceConfig | None = None
    material: MaterialConfig | None = None
    llm: LLMConfig | None = None
    tax_percent: float | None = Field(default=None, ge=0)
    overhead_percent: float | None = Field(default=None, ge=0)
    margin_percent: float | None = Field(default=None, ge=0)
    contingency_percent: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    privacy_mode: str | None = None
    llm_provider: str | None = None


class ConfigResponse(BaseModel):
    rates: dict[str, float]
    allowances: dict[str, float]
    material: dict[str, Any]
    llm: dict[str, Any]
    tax_percent: float
    overhead_percent: float
    margin_percent: float
    contingency_percent: float
    currency: str
    privacy_mode: str
    llm_provider: str
    app_version: str


def _env_path() -> Path:
    """Get the path to the .env file."""
    backend_root = Path(__file__).resolve().parents[3]  # backend/
    return backend_root / ".env"


def _read_env() -> dict[str, str]:
    """Read .env file into dict."""
    env_path = _env_path()
    if not env_path.exists():
        return {}
    result = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result


def _write_env(data: dict[str, str]) -> None:
    """Write dict to .env file."""
    env_path = _env_path()
    lines = [f"{k}={v}" for k, v in sorted(data.items())]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _update_env(data: dict[str, str]) -> None:
    """Update .env file with new values."""
    current = _read_env()
    current.update(data)
    _write_env(current)


@router.get("", response_model=ConfigResponse, tags=["Configuration"])
async def get_config() -> ConfigResponse:
    """Get current server configuration."""
    settings = get_settings()
    return ConfigResponse(
        rates=settings.__dict__.get("_rates_override", {
            "machine": settings.DEFAULT_MACHINE_RATE,
            "labor": settings.DEFAULT_LABOR_RATE,
            "setup": settings.DEFAULT_SETUP_RATE,
            "tool_change": settings.DEFAULT_TOOL_CHANGE_RATE,
            "programming": settings.DEFAULT_PROGRAMMING_RATE,
            "inspection": settings.DEFAULT_INSPECTION_RATE,
            "finishing": settings.DEFAULT_FINISHING_RATE,
            "deburr": settings.DEFAULT_DEBURR_RATE,
        }),
        allowances={
            "x": settings.DEFAULT_ALLOWANCE_MM,
            "y": settings.DEFAULT_ALLOWANCE_MM,
            "z": settings.DEFAULT_ALLOWANCE_MM,
        },
        material={
            "name": settings.DEFAULT_MATERIAL_NAME,
            "density_kg_m3": settings.DEFAULT_MATERIAL_DENSITY_KG_M3,
            "price_per_kg": settings.DEFAULT_MATERIAL_PRICE_PER_KG,
            "price_basis": "kg",
        },
        llm={
            "provider": settings.LLM_PROVIDER,
            "model": settings.NVIDIA_NIM_MODEL if settings.LLM_PROVIDER == "nvidia_nim" else settings.OPENROUTER_MODEL,
            "base_url": settings.NVIDIA_NIM_BASE_URL if settings.LLM_PROVIDER == "nvidia_nim" else settings.OPENROUTER_BASE_URL,
        },
        tax_percent=settings.TAX_PERCENT,
        overhead_percent=settings.OVERHEAD_PERCENT,
        margin_percent=settings.MARGIN_PERCENT,
        contingency_percent=settings.CONTINGENCY_PERCENT,
        currency=settings.DEFAULT_CURRENCY,
        privacy_mode=settings.PRIVACY_MODE,
        llm_provider=settings.LLM_PROVIDER,
        app_version=settings.APP_VERSION,
    )


@router.put("", response_model=ConfigResponse, tags=["Configuration"])
async def update_config(update: ConfigUpdate = Body(...)) -> ConfigResponse:
    """Update server configuration. Changes are persisted to .env and take effect immediately."""
    env_updates: dict[str, str] = {}

    if update.rates:
        env_updates["DEFAULT_MACHINE_RATE"] = str(update.rates.machine)
        env_updates["DEFAULT_LABOR_RATE"] = str(update.rates.labor)
        env_updates["DEFAULT_SETUP_RATE"] = str(update.rates.setup)
        env_updates["DEFAULT_TOOL_CHANGE_RATE"] = str(update.rates.tool_change)
        env_updates["DEFAULT_PROGRAMMING_RATE"] = str(update.rates.programming)
        env_updates["DEFAULT_INSPECTION_RATE"] = str(update.rates.inspection)
        env_updates["DEFAULT_FINISHING_RATE"] = str(update.rates.finishing)
        env_updates["DEFAULT_DEBURR_RATE"] = str(update.rates.deburr)

    if update.allowances:
        env_updates["DEFAULT_ALLOWANCE_MM"] = str(update.allowances.x)  # Using single value for now

    if update.material:
        env_updates["DEFAULT_MATERIAL_NAME"] = update.material.name
        env_updates["DEFAULT_MATERIAL_DENSITY_KG_M3"] = str(update.material.density_kg_m3)
        env_updates["DEFAULT_MATERIAL_PRICE_PER_KG"] = str(update.material.price_per_kg)

    if update.llm:
        env_updates["NVIDIA_NIM_BASE_URL"] = update.llm.base_url
        env_updates["NVIDIA_NIM_MODEL"] = update.llm.model
        env_updates["NVIDIA_NIM_TIMEOUT"] = str(update.llm.timeout)
        if update.llm.api_key:
            env_updates["NVIDIA_NIM_API_KEY"] = update.llm.api_key

    if update.tax_percent is not None:
        env_updates["TAX_PERCENT"] = str(update.tax_percent)
    if update.overhead_percent is not None:
        env_updates["OVERHEAD_PERCENT"] = str(update.overhead_percent)
    if update.margin_percent is not None:
        env_updates["MARGIN_PERCENT"] = str(update.margin_percent)
    if update.contingency_percent is not None:
        env_updates["CONTINGENCY_PERCENT"] = str(update.contingency_percent)
    if update.currency:
        env_updates["DEFAULT_CURRENCY"] = update.currency
    if update.privacy_mode:
        env_updates["PRIVACY_MODE"] = update.privacy_mode
    if update.llm_provider:
        env_updates["LLM_PROVIDER"] = update.llm_provider

    if env_updates:
        _update_env(env_updates)
        reset_settings_cache()
        manager.event_all_threadsafe(
            "config_updated", {"keys": sorted(env_updates.keys())}
        )

    return await get_config()


@router.get("/schema", tags=["Configuration"])
async def config_schema() -> dict[str, Any]:
    """Get JSON schema for configuration."""
    return ConfigUpdate.model_json_schema()