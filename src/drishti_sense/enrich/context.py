"""Static context enrichment: alert semantics, event age, recommended actions.

This is the piece that turns a raw alert into something a human district officer
can act on - it encodes GDACS alert-level semantics and safe-default guidance.
All text is factual/neutral; nothing here pretends to be an official warning.
"""
from __future__ import annotations

from datetime import datetime, timezone

from ..models import DisasterEvent

ALERT_SEMANTICS = {
    "Green": "Informational: monitoring situation, limited expected impact.",
    "Orange": "Potentially disastrous: authorities and residents should stay informed.",
    "Red": "Strong indication of disastrous conditions: immediate attention warranted.",
}

RECOMMENDED_ACTIONS = {
    "FL": [
        "Avoid low-lying roads and underpasses; never drive through floodwater.",
        "Move livestock and critical supplies above expected water levels.",
        "Keep phones charged; follow district administration channels.",
    ],
    "TC": [
        "Secure loose objects; tape/latch windows if in the forecast track.",
        "Prepare 72h water, food, medicines and power bank.",
        "Evacuate only on official orders; know your nearest shelter.",
    ],
    "EQ": [
        "Drop, cover, hold on during shaking; check for gas leaks after.",
        "Expect aftershocks; avoid damaged structures.",
        "Use SMS/messaging over calls to keep networks free.",
    ],
    "WF": [
        "Close windows/vents if smoke is present; N95 masks help.",
        "Prepare for possible evacuation orders near the fire front.",
        "Report new fire fronts to local authorities.",
    ],
    "DR": ["Conserve water; follow local advisories."],
    "VO": ["Follow official exclusion-zone guidance; N95 for ash."],
}

ALERT_ORDER = {"Red": 3, "Orange": 2, "Green": 1, "": 0}


def event_age_days(event: DisasterEvent) -> float:
    if not event.started_at:
        return 0.0
    try:
        start = datetime.fromisoformat(event.started_at.replace("Z", "+00:00"))
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - start).total_seconds() / 86400)
    except ValueError:
        return 0.0


def context_lines(event: DisasterEvent) -> list[str]:
    lines = [
        f"- Alert level: {event.alert_level or 'n/a'} ({ALERT_SEMANTICS.get(event.alert_level, 'unclassified')})",
        f"- Severity: {event.severity_text or 'n/a'}",
        f"- Onset: {event.started_at or 'unknown'} (age {event_age_days(event):.1f} days)",
    ]
    if event.country:
        lines.append(f"- Area: {event.country} (ISO3 {event.iso3 or 'n/a'})")
    actions = RECOMMENDED_ACTIONS.get(event.event_type, [])
    if actions:
        lines.append("- Recommended first-hour actions:")
        lines.extend(f"  {i}. {a}" for i, a in enumerate(actions, 1))
    return lines
