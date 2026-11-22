"""Deterministic SITREP generation (works fully offline, no LLM required).

The design idea: an *agentic* pipeline should still produce a good report when
the LLM is unavailable - so the template is the primary reporter, and the LLM
(see llm.py) is only an optional polisher that rewrites the advisory section.
"""
from __future__ import annotations

from ..models import DisasterEvent, SITREP, utc_now_iso
from .llm import polish_advisory

EVENT_TYPE_LABELS = {
    "FL": "Flood",
    "TC": "Tropical Cyclone",
    "EQ": "Earthquake",
    "WF": "Wildfire",
    "VO": "Volcano",
    "DR": "Drought",
}

# Bilingual headline templates (EN + HI). HI is plain, non-technical phrasing
# suitable for last-mile forwarding on WhatsApp / SMS.
HEADLINES_HI = {
    "FL": "बाढ़ की सूचना: {title} - सतर्क रहें, निचले इलाक़ों से बचें।",
    "TC": "चक्रवाती तूफ़ान की सूचना: {title} - सुरक्षा निर्देशों का पालन करें।",
    "EQ": "भूकंप की सूचना: {title} - बाद-वाले झटकों से सावधान रहें।",
    "WF": "जंगल की आग की सूचना: {title} - धुएँ से बचें, अधिकारियों के निर्देश मानें।",
    "VO": "ज्वालामुखी गतिविधि की सूचना: {title}",
    "DR": "सूखा स्थिति की सूचना: {title}",
    "": "आपदा सूचना: {title}",
}


def headline_en(event: DisasterEvent) -> str:
    label = EVENT_TYPE_LABELS.get(event.event_type, event.event_type or "Disaster")
    level = f" [{event.alert_level}]" if event.alert_level else ""
    return f"{label}{level} - {event.title}"


def headline_hi(event: DisasterEvent) -> str:
    template = HEADLINES_HI.get(event.event_type, HEADLINES_HI[""])
    return template.format(title=event.title)


def compose_sitrep(
    event: DisasterEvent,
    weather_lines: list[str],
    context_lines: list[str],
    map_path: str,
    llm_advisory: str = "",
) -> SITREP:
    label = EVENT_TYPE_LABELS.get(event.event_type, "Event")
    parts = [
        f"# First-Hour SITREP - {label}",
        "",
        f"**Generated:** {utc_now_iso()}  ",
        f"**Source:** {event.source}  ",
        f"**Event ID:** `{event.key}`",
        "",
        "## Summary",
        "",
        f"- {headline_en(event)}",
        *weather_lines,
        *context_lines,
    ]
    if event.report_url:
        parts += ["", f"Official source page: {event.report_url}"]
    if llm_advisory:
        parts += ["", "## Advisory (LLM-polished)", "", llm_advisory]
    parts += [
        "",
        "## Notes and limitations",
        "",
        "This report is an automated first pass from public alert feeds and open",
        "weather APIs. It is not an official warning. Satellite-derived damage and",
        "flood maps (Drishti Flood / Drishti Damage) are appended in later pipeline",
        "stages when available.",
    ]

    return SITREP(
        event=event,
        generated_at=utc_now_iso(),
        headline_en=headline_en(event),
        headline_hi=headline_hi(event),
        body_markdown="\n".join(parts),
    )


def generate(event: DisasterEvent, weather_lines: list[str], context_lines: list[str], map_path: str) -> SITREP:
    """Deterministic generation, with optional LLM polish if configured."""
    llm_advisory = polish_advisory(event, weather_lines, context_lines)
    return compose_sitrep(event, weather_lines, context_lines, map_path, llm_advisory)
