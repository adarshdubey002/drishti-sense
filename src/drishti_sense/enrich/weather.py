"""Weather nowcast enrichment via Open-Meteo (free, no API key).

Endpoint::

    https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..
        &current=temperature_2m,precipitation,weather_code
        &hourly=precipitation&forecast_days=3
"""
from __future__ import annotations

import logging
from typing import Optional

import requests

from ..config import settings
from ..models import DisasterEvent, WeatherNowcast, wmo_code_description

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def get_nowcast(event: DisasterEvent, timeout: int = 20) -> Optional[WeatherNowcast]:
    """Fetch current conditions + 48h precipitation for the event location."""
    if settings.offline:
        logger.info("Offline mode - skipping weather enrichment")
        return None
    params = {
        "latitude": event.lat,
        "longitude": event.lon,
        "current": "temperature_2m,precipitation,weather_code",
        "hourly": "precipitation",
        "forecast_days": 3,
        "timezone": "auto",
    }
    try:
        resp = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Open-Meteo failed for %s: %s", event.key, exc)
        return None

    current = data.get("current", {}) or {}
    hourly = data.get("hourly", {}) or {}
    times: list[str] = hourly.get("time", []) or []
    precip: list[float] = hourly.get("precipitation", []) or []
    precip_48h = sum(p or 0.0 for p in precip[:48])

    code = current.get("weather_code")
    return WeatherNowcast(
        lat=float(current.get("latitude", event.lat)),
        lon=float(current.get("longitude", event.lon)),
        temperature_c=current.get("temperature_2m"),
        precipitation_mm=current.get("precipitation"),
        precipitation_next_48h_mm=precip_48h,
        weather_description=wmo_code_description(code) if code is not None else "",
        fetched_at=current.get("time", ""),
    )
