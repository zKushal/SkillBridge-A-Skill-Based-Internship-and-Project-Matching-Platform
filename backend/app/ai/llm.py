"""Optional LLM adapter (OpenAI-compatible chat completions API). Disabled unless LLM_PROVIDER is configured.

Core features never depend on this module; callers must handle `None` results.
"""
from __future__ import annotations

import json
import logging

import httpx

from app.core.config import settings

log = logging.getLogger("skillbridge.llm")


def available() -> bool:
    return settings.LLM_PROVIDER == "openai_compatible" and bool(settings.LLM_BASE_URL and settings.LLM_MODEL)


def complete_json(system: str, user: str, timeout: float = 45.0) -> dict | None:
    if not available():
        return None
    try:
        r = httpx.post(
            settings.LLM_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"} if settings.LLM_API_KEY else {},
            json={
                "model": settings.LLM_MODEL,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "temperature": 0.4,
                "response_format": {"type": "json_object"},
            },
            timeout=timeout,
        )
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        return json.loads(content)
    except Exception as exc:
        log.warning("LLM request failed: %s", exc)
        return None
