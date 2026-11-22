"""USGS earthquake feed client.

Endpoint (public, documented, no key)::

    https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson
        &starttime=...&minmagnitude=...&orderby=time

Earthquakes below GDACS's mapping threshold still matter for regional situational
awareness, so Drishti keeps a second seismic source with a configurable floor.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import requests

from ..config import settings
from ..models import DisasterEvent, parse_usgs_feature

logger = logging.getLogger(__name__)

QUERY_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"


class USGSClient:
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.session = requests.Session()

    def fetch(
        self,
        min_magnitude: Optional[float] = None,
        lookback_hours: int = 24,
        limit: int = 50,
    ) -> list[DisasterEvent]:
        min_mag = min_magnitude if min_magnitude is not None else settings.usgs_min_magnitude
        starttime = (datetime.now(timezone.utc) - timedelta(hours=lookback_hours)).strftime(
            "%Y-%m-%dT%H:%M:%S"
        )
        params = {
            "format": "geojson",
            "starttime": starttime,
            "minmagnitude": min_mag,
            "orderby": "time",
            "limit": limit,
        }
        try:
            resp = self.session.get(QUERY_URL, params=params, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.warning("USGS fetch failed: %s", exc)
            return []

        events: list[DisasterEvent] = []
        for feature in resp.json().get("features", []):
            try:
                events.append(parse_usgs_feature(feature))
            except (KeyError, ValueError, TypeError) as exc:
                logger.warning("Skipping malformed USGS feature: %s", exc)
        return events
