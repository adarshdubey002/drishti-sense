"""NASA FIRMS active-fire hotspot feed (optional, needs a free MAP_KEY).

API (public, documented)::

    https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{bbox}/{day_range}/{source}

Get a free MAP_KEY by email signup: https://firms.modaps.eosdis.nasa.gov/api/map_key/

The client merges the two standard NRT products (VIIRS S-NPP + MODIS C6.1) and
keeps only confident detections, then clusters nothing on purpose - the raw
hotspots are enriched context for wildfire SITREPs, not a fire-perimeter product.
"""
from __future__ import annotations

import csv
import io
import logging
from typing import Optional

import requests

from ..config import settings
from ..models import DisasterEvent, utc_now_iso

logger = logging.getLogger(__name__)

FIRMS_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"


class FIRMSClient:
    """Hotspot fetcher. Returns a synthetic aggregated DisasterEvent per run."""

    def __init__(self, map_key: Optional[str] = None, timeout: int = 60):
        self.map_key = map_key or settings.firms_map_key
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self.map_key)

    def fetch(self, bbox: Optional[str] = None, day_range: Optional[int] = None) -> list[DisasterEvent]:
        """Return confident hotspots (min confidence 70) as a single aggregated event.

        ``bbox`` format: "west,south,east,north" in decimal degrees.
        """
        if not self.enabled:
            logger.info("FIRMS_MAP_KEY not set - skipping FIRMS feed")
            return []
        bbox = bbox or settings.firms_bbox
        day_range = day_range or settings.firms_day_range

        rows: list[dict] = []
        for source in ("VIIRS_SNPP_NRT", "MODIS_NRT"):
            url = f"{FIRMS_URL}/{self.map_key}/{bbox}/{day_range}/{source}"
            try:
                resp = requests.get(url, timeout=self.timeout)
                resp.raise_for_status()
                text = resp.text.strip()
                if text and not text.lower().startswith("invalid"):
                    rows.extend(csv.DictReader(io.StringIO(text)))
            except requests.RequestException as exc:
                logger.warning("FIRMS fetch failed for %s: %s", source, exc)

        confident = [r for r in rows if int(float(r.get("confidence", 0) or 0)) >= 70]
        if not confident:
            return []

        lats = [float(r["latitude"]) for r in confident]
        lons = [float(r["longitude"]) for r in confident]
        return [
            DisasterEvent(
                source="firms",
                event_type="WF",
                external_id=f"firms:WF:{bbox}:{utc_now_iso()[:13]}",
                title=f"{len(confident)} active-fire hotspots in bbox {bbox}",
                lat=sum(lats) / len(lats),
                lon=sum(lons) / len(lons),
                alert_level="Orange",
                severity_text=f"{len(confident)} confident detections (VIIRS+MODIS, >=70% confidence)",
                started_at=utc_now_iso(),
                report_url="https://firms.modaps.eosdis.nasa.gov/map/",
                raw={"n_hotspots": len(confident), "bbox": bbox},
            )
        ]
