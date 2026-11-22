"""Folium-based situation map for an event.

Renders: event point (colour-coded by alert level), an indicative radius ring,
a popup with key facts and the official report link. The HTML file references
OpenStreetMap tiles, so it looks right in any browser even when produced fully
offline during a replay.
"""
from __future__ import annotations

from pathlib import Path

import folium

from ..models import DisasterEvent

ALERT_COLOURS = {
    "Red": "red",
    "Orange": "orange",
    "Green": "green",
    "": "blue",
}

# Rough indicative ring radius (km) per event type - visual context only,
# NOT a hazard footprint. Real footprints come from GDACS geometry or the
# satellite pipeline.
DEFAULT_RING_KM = {
    "EQ": 30.0,
    "FL": 40.0,
    "TC": 120.0,
    "WF": 15.0,
    "DR": 60.0,
    "VO": 20.0,
}


def render_event_map(event: DisasterEvent, out_path: Path) -> Path:
    colour = ALERT_COLOURS.get(event.alert_level, "blue")
    ring_km = DEFAULT_RING_KM.get(event.event_type, 25.0)

    fmap = folium.Map(location=[event.lat, event.lon], zoom_start=8, control_scale=True)

    popup_html = f"""
    <div style="min-width:240px;font-family:sans-serif">
      <b>{event.title}</b><br/>
      Source: {event.source} &middot; Type: {event.event_type}<br/>
      Alert: <span style="color:{colour}"><b>{event.alert_level or 'n/a'}</b></span><br/>
      Severity: {event.severity_text or 'n/a'}<br/>
      Onset: {event.started_at or 'n/a'}<br/>
      {f'<a href="{event.report_url}" target="_blank">Official report</a>' if event.report_url else ''}
    </div>
    """
    folium.Marker(
        location=[event.lat, event.lon],
        popup=folium.Popup(popup_html, max_width=320),
        icon=folium.Icon(color=colour, icon="info-sign"),
    ).add_to(fmap)

    folium.Circle(
        location=[event.lat, event.lon],
        radius=ring_km * 1000,
        color=colour,
        fill=True,
        fill_opacity=0.08,
        weight=1.5,
        tooltip=f"Indicative context ring ~{ring_km:.0f} km (visual aid, not a hazard footprint)",
    ).add_to(fmap)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fmap.save(str(out_path))
    return out_path
