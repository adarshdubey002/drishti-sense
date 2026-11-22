"""Telegram delivery (optional, plain Bot API - no heavy SDK).

Configure via env::

    TELEGRAM_BOT_TOKEN=123456:ABC...
    TELEGRAM_CHAT_ID=-1001234567890

When unset, every function is a safe no-op that logs - the pipeline keeps
working and artifacts still land on disk.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import requests

from ..config import settings

logger = logging.getLogger(__name__)

BOT_API = "https://api.telegram.org/bot"


def _post(method: str, **kwargs) -> Optional[dict]:
    if not settings.telegram_enabled:
        logger.info("Telegram not configured - skipping %s", method)
        return None
    try:
        resp = requests.post(f"{BOT_API}{settings.telegram_bot_token}/{method}", timeout=30, **kwargs)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        logger.warning("Telegram %s failed: %s", method, exc)
        return None


def send_message(text: str) -> Optional[dict]:
    """Send a plain-text message (Markdown parse mode, silently degrades)."""
    return _post(
        "sendMessage",
        json={
            "chat_id": settings.telegram_chat_id,
            "text": text[:4096],
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        },
    )


def send_document(path: Path, caption: str = "") -> Optional[dict]:
    """Upload a file (e.g. the SITREP map) as a document."""
    if not settings.telegram_enabled or not path.exists():
        logger.info("Telegram document skipped (%s)", path)
        return None
    with path.open("rb") as fh:
        return _post(
            "sendDocument",
            data={"chat_id": settings.telegram_chat_id, "caption": caption[:1024]},
            files={"document": (path.name, fh)},
        )
