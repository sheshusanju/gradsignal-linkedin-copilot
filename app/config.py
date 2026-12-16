"""Runtime configuration and API key resolution."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH, override=False)

PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    "google_ai": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
        "label": "Google AI",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "label": "OpenAI",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "label": "Groq",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openai/gpt-4o-mini",
        "label": "OpenRouter",
    },
    "ollama": {
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "llama3.1:8b",
        "label": "Ollama (Local)",
    },
    "custom": {
        "base_url": "",
        "model": "",
        "label": "Custom OpenAI-Compatible",
    },
    "heuristic": {
        "base_url": "",
        "model": "deterministic-v1",
        "label": "Heuristic Preview",
    },
}


@dataclass(slots=True)
class LLMRuntimeConfig:
    """Effective LLM settings for a single request or server default."""

    provider: str
    api_key: str
    model: str
    base_url: str

    @property
    def is_ai_enabled(self) -> bool:
        if self.provider == "heuristic":
            return False
        if self.provider == "ollama":
            return bool(self.base_url and self.model)
        return bool(self.api_key and self.base_url and self.model)

    def masked_key(self) -> str:
        if not self.api_key:
            return ""
        if len(self.api_key) <= 8:
            return "*" * len(self.api_key)
        return f"{self.api_key[:4]}...{self.api_key[-4:]}"


def get_db_path() -> Path:
    raw = os.getenv("GRADSIGNAL_DB_PATH", str(BASE_DIR / "data" / "gradsignal.db"))
    path = Path(raw)
    if not path.is_absolute():
        path = (BASE_DIR / path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def resolve_llm_config(
    header_provider: str | None = None,
    header_api_key: str | None = None,
    header_model: str | None = None,
    header_base_url: str | None = None,
) -> LLMRuntimeConfig:
    """Resolve effective LLM configuration with request-header override priority."""
    load_dotenv(ENV_PATH, override=False)

    provider = (header_provider or os.getenv("LLM_PROVIDER") or "google_ai").strip().lower()
    if provider not in PROVIDER_DEFAULTS:
        provider = "custom"

    defaults = PROVIDER_DEFAULTS[provider]
    api_key = (header_api_key if header_api_key is not None else os.getenv("LLM_API_KEY", "")).strip()
    model = (header_model or os.getenv("LLM_MODEL") or defaults["model"]).strip()
    base_url = (header_base_url or os.getenv("LLM_BASE_URL") or defaults["base_url"]).strip().rstrip("/")

    return LLMRuntimeConfig(
        provider=provider,
        api_key=api_key,
        model=model,
        base_url=base_url,
    )


def save_local_env(provider: str, api_key: str, model: str, base_url: str) -> None:
    """Persist LLM configuration to the gitignored local .env file."""
    existing_lines: list[str] = []
    if ENV_PATH.exists():
        existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    updates = {
        "LLM_PROVIDER": provider.strip().lower(),
        "LLM_API_KEY": api_key.strip(),
        "LLM_MODEL": model.strip(),
        "LLM_BASE_URL": base_url.strip(),
    }

    seen: set[str] = set()
    new_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        key = line.split("=", 1)[0].strip()
        if key in updates:
            new_lines.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            new_lines.append(line)

    for key, val in updates.items():
        if key not in seen:
            new_lines.append(f"{key}={val}")

    ENV_PATH.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    for key, val in updates.items():
        os.environ[key] = val
