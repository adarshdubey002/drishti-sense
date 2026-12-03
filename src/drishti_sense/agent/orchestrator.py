"""Orchestration loop: alert in -> enriched SITREP out.

The default plan is explicit and deterministic (order matters: enrichment before
reporting, map before notification). An LLM planner can later *choose* tools from
the registry (agent/tools.py) for smarter behaviour, but a disaster pipeline must
have a reliable floor - which is exactly what this module guarantees.

Pipeline per event::

    [new event] -> dedupe -> weather nowcast -> situation map
               -> SITREP (EN + HI) -> outputs/ -> Telegram (optional)
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..config import settings
from ..enrich.context import context_lines
from ..enrich.weather import get_nowcast
from ..models import DisasterEvent, SITREP, utc_now_iso
from ..notify import telegram
from ..report.template import generate as generate_sitrep
from ..store import SeenStore
from ..viz.map import render_event_map

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    event: DisasterEvent
    sitrep: Optional[SITREP]
    report_path: Optional[str]
    map_path: Optional[str]
    weather_skipped: bool
    notified: bool


class Orchestrator:
    def __init__(self, seen_store: Optional[SeenStore] = None):
        self.seen = seen_store or SeenStore(settings.seen_store_path)

    # -- core ---------------------------------------------------------------
    def process_event(self, event: DisasterEvent, notify: bool = True) -> PipelineResult:
        """Run the full enrichment->report->notify pipeline for one event."""
        weather = get_nowcast(event)
        weather_lines = weather.as_lines() if weather else ["- Weather: skipped (offline mode)"]
        ctx_lines = context_lines(event)

        map_path = settings.output_dir / "maps" / f"{_safe(event.key)}.html"
        render_event_map(event, map_path)

        sitrep = generate_sitrep(event, weather_lines, ctx_lines, str(map_path))

        event_dir = settings.output_dir / "sitreps"
        event_dir.mkdir(parents=True, exist_ok=True)
        report_path = event_dir / f"{_safe(event.key)}_{utc_now_iso().replace(':', '')}.md"
        report_path.write_text(sitrep.body_markdown, encoding="utf-8")
        (event_dir / f"{_safe(event.key)}_event.json").write_text(event.to_json(), encoding="utf-8")

        notified = False
        if notify and settings.telegram_enabled:
            telegram.send_message(f"*{sitrep.headline_en}*\n{sitrep.headline_hi}")
            telegram.send_document(map_path, caption=sitrep.headline_en)
            notified = True

        logger.info("SITREP for %s -> %s", event.key, report_path)
        return PipelineResult(
            event=event,
            sitrep=sitrep,
            report_path=str(report_path),
            map_path=str(map_path),
            weather_skipped=weather is None,
            notified=notified,
        )

    # -- watch loop -----------------------------------------------------------
    def poll_once(self, notify: bool = True) -> list[PipelineResult]:
        """Single poll cycle: fetch, dedupe, process every new event."""
        from ..feeds.firms import FIRMSClient
        from ..feeds.gdacs import GDACSClient
        from ..feeds.usgs import USGSClient

        events: list[DisasterEvent] = []
        events.extend(GDACSClient().fetch())
        events.extend(USGSClient().fetch())
        events.extend(FIRMSClient().fetch())

        # Keep failed events eligible for retry: mark each event only after its
        # complete report/map/notification pipeline has succeeded.
        new_events = [e for e in events if self.seen.is_new(e.key)]
        results: list[PipelineResult] = []
        for event in new_events:
            try:
                result = self.process_event(event, notify=notify)
            except Exception:
                logger.exception("Processing failed for %s; it will be retried", event.key)
                continue
            self.seen.mark_seen(event.key, utc_now_iso())
            results.append(result)

        logger.info("Poll: %d events, %d new, %d processed", len(events), len(new_events), len(results))
        return results

    def run_watch_loop(self, notify: bool = True) -> None:
        """Long-running loop. Ctrl-C to stop."""
        logger.info(
            "Watch loop started (every %ds). Telegram=%s LLM=%s",
            settings.poll_interval_seconds,
            settings.telegram_enabled,
            settings.llm_enabled,
        )
        while True:
            try:
                self.poll_once(notify=notify)
            except Exception as exc:  # noqa: BLE001 - loop must survive
                logger.exception("Poll cycle failed: %s", exc)
            time.sleep(settings.poll_interval_seconds)

    # -- replay ---------------------------------------------------------------
    def replay_event(self, event: DisasterEvent) -> PipelineResult:
        """Offline replay of a bundled/historical event (no network, no LLM)."""
        return self.process_event(event, notify=False)


def _safe(key: str) -> str:
    return key.replace(":", "_").replace("/", "_")


def load_event_from_json(path: Path, pick: int = 0) -> DisasterEvent:
    """Load a DisasterEvent either from a serialized event JSON or a feed dump.

    Supports three formats:
      * serialized DisasterEvent (has "external_id") - as written by process_event
      * GDACS GeoJSON FeatureCollection/Feature (properties.eventtype, properties.eventid)
      * USGS GeoJSON FeatureCollection/Feature (properties.mag, properties.place)

    USGS and GDACS features are auto-detected and routed to the correct parser,
    so the same ``--input`` flag works for both sample files.
    """
    data = json.loads(path.read_text(encoding="utf-8"))

    if isinstance(data, dict) and "external_id" in data:
        raw = data.pop("raw", {})
        return DisasterEvent(**data, raw=raw)

    if isinstance(data, dict) and "features" in data:
        feature = data["features"][pick]
        return _parse_geojson_feature(feature, path, pick)

    if isinstance(data, dict) and "geometry" in data:
        return _parse_geojson_feature(data, path, pick)

    raise ValueError(f"Unrecognised event JSON format in {path}")


def _parse_geojson_feature(feature: dict, path: Path, pick: int = 0) -> DisasterEvent:
    """Route a GeoJSON feature to the correct feed parser.

    USGS earthquake features have ``mag`` and ``place`` in properties;
    GDACS features have ``eventtype`` and ``eventid``. Routing correctly
    avoids field-mapping bugs (e.g. USGS ``url`` is a string, GDACS ``url``
    is a dict).
    """
    from ..models import parse_gdacs_feature, parse_usgs_feature

    props = feature.get("properties", {}) or {}
    if "mag" in props and "place" in props:
        return parse_usgs_feature(feature)

    event = parse_gdacs_feature(feature)
    if event is None:
        raise ValueError(f"Feature #{pick} in {path} has no usable coordinates")
    return event
