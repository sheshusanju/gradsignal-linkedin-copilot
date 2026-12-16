"""Provider-agnostic async LLM client for OpenAI-compatible endpoints."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from app.config import LLMRuntimeConfig


class LLMClientError(RuntimeError):
    """Raised when an upstream LLM provider call fails or returns invalid JSON."""


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMClientError(f"Model returned non-JSON payload: {exc}") from exc

    if not isinstance(parsed, dict):
        raise LLMClientError("Model JSON root must be an object.")
    return parsed


async def chat_json(
    cfg: LLMRuntimeConfig,
    system_prompt: str,
    user_prompt: str,
    timeout_seconds: float = 35.0,
) -> dict[str, Any]:
    """Send a structured chat completion request and return parsed JSON."""
    if not cfg.is_ai_enabled:
        raise LLMClientError("No API key or local model endpoint configured.")

    url = f"{cfg.base_url}/chat/completions"
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"

    payload: dict[str, Any] = {
        "model": cfg.model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if cfg.provider in {"openai", "groq", "google_ai"}:
        payload["response_format"] = {"type": "json_object"}

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        try:
            resp = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise LLMClientError(f"Network error calling {cfg.provider}: {exc}") from exc

        # Retry once without response_format if a custom/provider endpoint rejects it.
        if resp.status_code == 400 and "response_format" in payload:
            payload.pop("response_format", None)
            try:
                resp = await client.post(url, headers=headers, json=payload)
            except httpx.HTTPError as exc:
                raise LLMClientError(f"Network error calling {cfg.provider}: {exc}") from exc

    if resp.status_code >= 400:
        detail = resp.text[:260].replace("\n", " ")
        raise LLMClientError(f"{cfg.provider} HTTP {resp.status_code}: {detail}")

    data = resp.json()
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMClientError("Unexpected response structure from LLM provider.") from exc

    return _extract_json_object(content)


async def test_connection(cfg: LLMRuntimeConfig) -> dict[str, Any]:
    """Verify live API key connectivity and measure latency."""
    if not cfg.is_ai_enabled:
        return {
            "ok": False,
            "provider": cfg.provider,
            "model": cfg.model,
            "latency_ms": 0,
            "message": "No API key provided. Running in Heuristic Preview mode.",
        }

    started = time.perf_counter()
    try:
        result = await chat_json(
            cfg,
            system_prompt="Respond strictly with JSON: {\"status\": \"ok\"}",
            user_prompt="Ping check.",
            timeout_seconds=15.0,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "ok": True,
            "provider": cfg.provider,
            "model": cfg.model,
            "latency_ms": elapsed_ms,
            "message": f"Connected ({result.get('status', 'ok')}) in {elapsed_ms} ms.",
        }
    except LLMClientError as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "ok": False,
            "provider": cfg.provider,
            "model": cfg.model,
            "latency_ms": elapsed_ms,
            "message": str(exc),
        }
