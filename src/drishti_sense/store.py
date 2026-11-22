"""Persistent seen-event store for deduplication across poll cycles.

A tiny JSON-file store is deliberate here: the flagship pipeline (drishti-pipeline)
upgrades this to Redis/Kafka, and keeping the local version dependency-free makes
the single-machine story simple and auditable.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class SeenStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._seen: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                self._seen = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Seen store unreadable, starting fresh: %s", exc)
                self._seen = {}

    def is_new(self, key: str) -> bool:
        return key not in self._seen

    def mark_seen(self, key: str, when: str) -> None:
        self._seen[key] = when
        self._flush()

    def _flush(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._seen, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def __len__(self) -> int:
        return len(self._seen)
