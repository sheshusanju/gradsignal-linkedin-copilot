"""LLM provider and API key configuration endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Header

from app.config import (
    PROVIDER_DEFAULTS,
    LLMRuntimeConfig,
    resolve_llm_config,
    save_local_env,
)
from app.models import LLMSettingsPayload, LLMSettingsStatus
from app.services.llm_client import test_connection

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/providers")
def list_providers() -> dict:
    return PROVIDER_DEFAULTS


@router.get("", response_model=LLMSettingsStatus)
def get_settings_status(
    x_llm_provider: str | None = Header(default=None),
    x_llm_api_key: str | None = Header(default=None),
    x_llm_model: str | None = Header(default=None),
    x_llm_base_url: str | None = Header(default=None),
) -> LLMSettingsStatus:
    cfg = resolve_llm_config(
        header_provider=x_llm_provider,
        header_api_key=x_llm_api_key,
        header_model=x_llm_model,
        header_base_url=x_llm_base_url,
    )
    label = PROVIDER_DEFAULTS.get(cfg.provider, PROVIDER_DEFAULTS["custom"])["label"]
    return LLMSettingsStatus(
        provider=cfg.provider,
        provider_label=label,
        model=cfg.model,
        base_url=cfg.base_url,
        has_key=bool(cfg.api_key),
        masked_key=cfg.masked_key(),
        ai_enabled=cfg.is_ai_enabled,
    )


@router.post("/save", response_model=LLMSettingsStatus)
def save_settings(payload: LLMSettingsPayload) -> LLMSettingsStatus:
    provider = payload.provider.strip().lower()
    defaults = PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS["custom"])
    model = (payload.model or defaults["model"]).strip()
    base_url = (payload.base_url or defaults["base_url"]).strip().rstrip("/")
    api_key = payload.api_key.strip()

    if payload.save_to_env:
        save_local_env(provider=provider, api_key=api_key, model=model, base_url=base_url)

    cfg = LLMRuntimeConfig(
        provider=provider,
        api_key=api_key,
        model=model,
        base_url=base_url,
    )
    return LLMSettingsStatus(
        provider=cfg.provider,
        provider_label=defaults["label"],
        model=cfg.model,
        base_url=cfg.base_url,
        has_key=bool(cfg.api_key),
        masked_key=cfg.masked_key(),
        ai_enabled=cfg.is_ai_enabled,
    )


@router.post("/test-key")
async def test_api_key(payload: LLMSettingsPayload) -> dict:
    provider = payload.provider.strip().lower()
    defaults = PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS["custom"])
    cfg = LLMRuntimeConfig(
        provider=provider,
        api_key=payload.api_key.strip(),
        model=(payload.model or defaults["model"]).strip(),
        base_url=(payload.base_url or defaults["base_url"]).strip().rstrip("/"),
    )
    return await test_connection(cfg)
