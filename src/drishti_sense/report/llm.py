"""Optional LLM polish for the advisory section of a SITREP.

Works with any OpenAI-compatible chat-completions endpoint (OpenAI, Azure,
Ollama, vLLM...). Configure via env::

    LLM_API_BASE=https://api.openai.com/v1
    LLM_API_KEY=sk-...
    LLM_MODEL=gpt-4o-mini

If unset - or if the call fails for any reason - we silently fall back to the
deterministic template. The pipeline must never break because an LLM did.
"""
from __future__ import annotations

import logging

import requests

from ..config import settings
from ..models import DisasterEvent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a disaster-information officer writing a short public advisory. "
    "Given a structured draft, rewrite ONLY the advisory section: 5-8 lines, plain "
    "language, concrete actions, no invented facts, no speculation about numbers "
    "not present in the draft. Output plain text only."
)


def polish_advisory(event: DisasterEvent, weather_lines: list[str], context_lines: list[str]) -> str:
    """Return an LLM-polished advisory, or '' when unavailable/disabled."""
    if not settings.llm_enabled:
        return ""
    draft = "\n".join(
        [
            f"Event: {event.title} (type {event.event_type}, alert {event.alert_level})",
            f"Area: {event.country or 'unknown'}",
            *weather_lines,
            *context_lines,
        ]
    )
    payload = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Draft:\n{draft}"},
        ],
        "temperature": 0.2,
        "max_tokens": 400,
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    try:
        resp = requests.post(
            f"{settings.llm_api_base.rstrip('/')}/chat/completions",
            json=payload,
            headers=headers,
            timeout=45,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"].strip()
        return content
    except (requests.RequestException, KeyError, ValueError) as exc:
        logger.warning("LLM polish unavailable, using template only: %s", exc)
        return ""
