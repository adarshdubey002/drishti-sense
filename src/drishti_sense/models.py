"""Normalised domain models shared by every feed, tool and reporter.

Each upstream feed (GDACS, USGS, FIRMS) speaks its own dialect. Everything is
converted into a :class:`DisasterEvent` at the boundary so the rest of the
pipeline stays feed-agnostic.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass
class DisasterEvent:
    """A single disaster event, normalised across feeds."""

    source: str  # "gdacs" | "usgs" | "firms"
    event_type: str  # "FL" | "TC" | "EQ" | "WF"
    external_id: str  # stable id at the source, e.g. "gdacs:FL:1104216:12"
    title: str
    country: str = ""
    iso3: str = ""
    lat: float = 0.0
    lon: float = 0.0
    alert_level: str = ""  # Green | Orange | Red (GDACS convention)
    severity_text: str = ""
    started_at: str = ""  # ISO 8601 string
    report_url: str = ""
    geometry_url: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def key(self) -> str:
        """Deduplication key used by the seen-store."""
        return self.external_id

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass
class WeatherNowcast:
    """Current weather + short rain forecast for an event location."""

    lat: float
    lon: float
    temperature_c: Optional[float] = None
    precipitation_mm: Optional[float] = None
    precipitation_next_48h_mm: Optional[float] = None
    weather_description: str = ""
    fetched_at: str = ""

    def as_lines(self) -> list[str]:
        lines = [f"- Location: {self.lat:.3f}, {self.lon:.3f}"]
        if self.temperature_c is not None:
            lines.append(f"- Temperature: {self.temperature_c:.1f} degC")
        if self.precipitation_mm is not None:
            lines.append(f"- Precipitation (current hour): {self.precipitation_mm:.1f} mm")
        if self.precipitation_next_48h_mm is not None:
            lines.append(f"- Forecast precipitation (next 48h): {self.precipitation_next_48h_mm:.1f} mm")
        if self.weather_description:
            lines.append(f"- Conditions: {self.weather_description}")
        return lines or ["- No weather data available"]


@dataclass
class SITREP:
    """Situation report produced for one event."""

    event: DisasterEvent
    generated_at: str
    weather: Optional[WeatherNowcast] = None
    headline_en: str = ""
    headline_hi: str = ""
    body_markdown: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "event": self.event.to_dict(),
            "generated_at": self.generated_at,
            "weather": asdict(self.weather) if self.weather else None,
            "headline_en": self.headline_en,
            "headline_hi": self.headline_hi,
            "body_markdown": self.body_markdown,
        }


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Feed-specific parsers
# ---------------------------------------------------------------------------

_WMO_DESCRIPTION = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    51: "light drizzle",
    53: "drizzle",
    55: "heavy drizzle",
    61: "light rain",
    63: "rain",
    65: "heavy rain",
    80: "rain showers",
    81: "heavy rain showers",
    82: "violent rain showers",
    95: "thunderstorm",
    96: "thunderstorm with hail",
}


def wmo_code_description(code: int) -> str:
    return _WMO_DESCRIPTION.get(code, f"weather code {code}")


def _first_coord_pair(coords):
    """Recursively find the first [lon, lat] numeric pair in nested coordinates."""
    if not isinstance(coords, (list, tuple)):
        return None
    if (
        len(coords) >= 2
        and isinstance(coords[0], (int, float))
        and isinstance(coords[1], (int, float))
    ):
        return float(coords[0]), float(coords[1])
    for item in coords:
        pair = _first_coord_pair(item)
        if pair is not None:
            return pair
    return None


def parse_gdacs_feature(feature: dict[str, Any]) -> Optional[DisasterEvent]:
    """Convert one GDACS GeoJSON Feature into a DisasterEvent.

    Returns ``None`` for features without a usable coordinate (the live feed
    mixes centroid points with polygon/empty-geometry entries).
    """
    props = feature.get("properties", {}) or {}
    geom = feature.get("geometry", {}) or {}
    pair = _first_coord_pair(geom.get("coordinates") or [])
    if pair is None:
        return None
    lon, lat = pair
    # GDACS 'url' is normally a dict with report/details/geometry keys.
    # Defensive: tolerate string-typed url (some feeds/mocks use a plain URL).
    urls = props.get("url", {})
    if isinstance(urls, str):
        urls = {"report": urls, "details": ""}
    elif not isinstance(urls, dict):
        urls = {}
    severity = props.get("severitydata", {}) or {}
    event_type = props.get("eventtype", "")
    event_id = props.get("eventid", "")
    episode_id = props.get("episodeid", "")

    return DisasterEvent(
        source="gdacs",
        event_type=event_type,
        external_id=f"gdacs:{event_type}:{event_id}:{episode_id}",
        title=props.get("name") or props.get("eventname") or f"{event_type} event {event_id}",
        country=props.get("country", ""),
        iso3=props.get("iso3", ""),
        lat=lat,
        lon=lon,
        alert_level=props.get("alertlevel", ""),
        severity_text=severity.get("severitytext", ""),
        started_at=props.get("fromdate", ""),
        report_url=urls.get("report", ""),
        geometry_url=urls.get("geometry", ""),
        raw=props,
    )


def parse_usgs_feature(feature: dict[str, Any]) -> DisasterEvent:
    """Convert one USGS earthquake GeoJSON Feature into a DisasterEvent."""
    props = feature.get("properties", {}) or {}
    geom = feature.get("geometry", {}) or {}
    coords = geom.get("coordinates")
    if not isinstance(coords, (list, tuple)) or len(coords) < 2:
        raise ValueError("USGS feature is missing valid longitude/latitude coordinates")
    try:
        lon, lat = float(coords[0]), float(coords[1])
        depth = float(coords[2]) if len(coords) > 2 and coords[2] is not None else 0.0
        mag = float(props.get("mag") or 0.0)
    except (TypeError, ValueError) as exc:
        raise ValueError("USGS feature contains non-numeric magnitude or coordinates") from exc
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError(f"USGS feature coordinates out of range: ({lat}, {lon})")
    place = props.get("place", "") or ""
    quake_id = props.get("code") or props.get("id") or feature.get("id") or ""
    if not quake_id:
        raise ValueError("USGS feature is missing a stable event identifier")

    return DisasterEvent(
        source="usgs",
        event_type="EQ",
        external_id=f"usgs:EQ:{quake_id}",
        title=f"M {mag:.1f} earthquake - {place}",
        country=place.split(",")[-1].strip() if "," in place else place,
        lat=lat,
        lon=lon,
        alert_level=(props.get("alert", "") or "").capitalize(),  # USGS: green/yellow/orange/red
        severity_text=f"Magnitude {mag:.1f}, depth {depth:.0f} km",
        started_at=datetime.fromtimestamp(
            (props.get("time") or 0) / 1000, tz=timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        if props.get("time")
        else "",
        report_url=props.get("url", ""),
        geometry_url="",
        raw=props,
    )
def calculate_priority(event: DisasterEvent) -> int:
    """Calculate a basic disaster priority score from available information."""

    score = 0

    # Alert level
    alert = event.alert_level.lower()

    if alert == "red":
        score += 40
    elif alert == "orange":
        score += 25
    elif alert == "yellow":
        score += 15
    elif alert == "green":
        score += 5

    # Disaster type
    if event.event_type in ("FL", "TC"):
        score += 25
    elif event.event_type == "EQ":
        score += 20
    elif event.event_type == "WF":
        score += 15

    # Severity information
    if event.severity_text:
        score += 10

    return min(score, 100)      
def rank_events(events: list[DisasterEvent]) -> list[DisasterEvent]:
    """Sort disaster events from highest to lowest priority."""

    return sorted(
        events,
        key=calculate_priority,
        reverse=True,
    )  
def classify_priority(score: int) -> str:
    """Convert a numerical priority score into a risk category."""

    if score >= 61:
        return "Critical"
    elif score >= 41:
        return "High"
    elif score >= 21:
        return "Moderate"
    else:
        return "Low"
