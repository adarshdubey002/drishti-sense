"""GDACS feed client.

Verified endpoint (tested 2026-11)::

    GET https://www.gdacs.org/gdacsapi/api/events/geteventlist/MAP?eventtype=FL

Returns a GeoJSON FeatureCollection whose properties include ``eventid``,
``episodeid``, ``alertlevel``, ``country``, ``iso3``, ``fromdate``,
``severitydata`` and per-event URLs. No API key is required.

Event-type codes: FL (flood), TC (tropical cyclone), EQ (earthquake),
WF (wildfire), VO (volcano), DR (drought).
"""
from __future__ import annotations

import logging
from typing import Optional

import requests

from ..config import settings
from ..models import DisasterEvent, parse_gdacs_feature

logger = logging.getLogger(__name__)

VALID_EVENT_TYPES = {"FL", "TC", "EQ", "WF", "VO", "DR"}


class GDACSClient:
    def __init__(self, base_url: Optional[str] = None, timeout: int = 30):
        self.base_url = base_url or settings.gdacs_base_url
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "drishti-sense/0.1 (research prototype)"})

    def fetch_raw(self, event_type: str) -> dict:
        if event_type not in VALID_EVENT_TYPES:
            raise ValueError(f"Unknown GDACS event type: {event_type}")
        resp = self.session.get(self.base_url, params={"eventtype": event_type}, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def fetch(self, event_types: Optional[list[str]] = None) -> list[DisasterEvent]:
        """Fetch current events for the given types and normalise them."""
        events: list[DisasterEvent] = []
        seen_keys: set[str] = set()
        for etype in event_types or settings.gdacs_event_types:
            try:
                data = self.fetch_raw(etype)
            except requests.RequestException as exc:
                logger.warning("GDACS fetch failed for %s: %s", etype, exc)
                continue
            for feature in data.get("features", []):
                try:
                    event = parse_gdacs_feature(feature)
                except (KeyError, ValueError, TypeError) as exc:
                    logger.warning("Skipping malformed GDACS feature: %s", exc)
                    continue
                if event is None or event.key in seen_keys:
                    continue  # skip polygon/empty entries and centroid duplicates
                seen_keys.add(event.key)
                events.append(event)
        return events

    def fetch_event_geometry(self, event: DisasterEvent) -> Optional[dict]:
        """Optionally pull the polygon/geometry for an event (alerts, footprints)."""
        if not event.geometry_url:
            return None
        try:
            resp = self.session.get(event.geometry_url, timeout=self.timeout)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Geometry fetch failed for %s: %s", event.key, exc)
            return None
