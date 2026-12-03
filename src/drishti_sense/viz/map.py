"""Folium-based situation map for an event.

The context ring is a visual aid, not a hazard footprint. External event text
is escaped before being inserted into the generated HTML popup.
"""
from __future__ import annotations

import html
from pathlib import Path

import folium

from ..models import DisasterEvent

ALERT_COLOURS = {
    "Red": "red",
    "Orange": "orange",
    "Green": "green",
    "": "blue",
}

DEFAULT_RING_KM = {
    "EQ": 30.0,
    "FL": 40.0,
    "TC": 120.0,
    "WF": 15.0,
    "DR": 60.0,
    "VO": 20.0,
}


def render_event_map(event: DisasterEvent, out_path: Path) -> Path:
    if not (-90 <= event.lat <= 90 and -180 <= event.lon <= 180):
        raise ValueError(f"Invalid event coordinates: ({event.lat}, {event.lon})")

    colour = ALERT_COLOURS.get(event.alert_level, "blue")
    ring_km = DEFAULT_RING_KM.get(event.event_type, 25.0)
    fmap = folium.Map(location=[event.lat, event.lon], zoom_start=8, control_scale=True)

    title = html.escape(str(event.title))
    source = html.escape(str(event.source))
    event_type = html.escape(str(event.event_type))
    alert_level = html.escape(str(event.alert_level or "n/a"))
    severity = html.escape(str(event.severity_text or "n/a"))
    started_at = html.escape(str(event.started_at or "n/a"))
    report_url = html.escape(str(event.report_url), quote=True)
    report_link = (
        f'<a href="{report_url}" target="_blank" rel="noopener noreferrer">Official report</a>'
        if report_url.startswith(("https://", "http://")) else ""
    )
    popup_html = f"""
    <div style="min-width:240px;font-family:sans-serif">
      <b>{title}</b><br/>
      Source: {source} &middot; Type: {event_type}<br/>
      Alert: <span style="color:{colour}"><b>{alert_level}</b></span><br/>
      Severity: {severity}<br/>
      Onset: {started_at}<br/>
      {report_link}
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
