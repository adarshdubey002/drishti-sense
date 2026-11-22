"""Tool registry for the Drishti agent.

Tools are plain callables with structured descriptions (the same shape an LLM
function-calling planner would consume). The default orchestrator runs them in a
fixed, dependency-aware order; plugging in an LLM planner later means letting a
model *choose* tools from this registry instead of following the fixed plan -
the tool surface does not change.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from ..config import settings
from ..enrich.context import context_lines as build_context_lines
from ..enrich.weather import get_nowcast
from ..feeds.firms import FIRMSClient
from ..feeds.gdacs import GDACSClient
from ..feeds.usgs import USGSClient
from ..models import DisasterEvent, WeatherNowcast
from ..notify import telegram
from ..report.template import generate as generate_sitrep
from ..viz.map import render_event_map


@dataclass
class Tool:
    name: str
    description: str
    fn: Callable[..., Any]
    args_spec: dict[str, str]  # arg name -> description


def fetch_events() -> list[DisasterEvent]:
    """Poll all enabled feeds (GDACS + USGS + optional FIRMS) and merge results."""
    events: list[DisasterEvent] = []
    events.extend(GDACSClient().fetch())
    events.extend(USGSClient().fetch())
    events.extend(FIRMSClient().fetch())
    return events


def get_weather(event: DisasterEvent) -> WeatherNowcast | None:
    """Open-Meteo nowcast + 48h rain forecast for the event location."""
    return get_nowcast(event)


def make_map(event: DisasterEvent) -> str:
    """Render a folium situation map; returns the HTML path."""
    out = settings.output_dir / "maps" / f"{_safe(event.key)}.html"
    return str(render_event_map(event, out))


def compose_report(
    event: DisasterEvent,
    weather_lines: list[str],
    context_lines: list[str],
    map_path: str,
):
    """Generate the SITREP (deterministic template + optional LLM polish)."""
    return generate_sitrep(event, weather_lines, context_lines, map_path)


def send_notification(headline_en: str, headline_hi: str, report_path: str, map_path: str) -> None:
    """Deliver the SITREP to Telegram (no-op if not configured)."""
    telegram.send_message(f"*{headline_en}*\n{headline_hi}\n\n{report_path}")
    telegram.send_document(map_path and __import__("pathlib").Path(map_path), caption=headline_en)


def _safe(key: str) -> str:
    return key.replace(":", "_").replace("/", "_")


def default_registry() -> dict[str, Tool]:
    """Build the tool registry. Tools are described LLM-function-call style."""
    return {
        "fetch_events": Tool(
            name="fetch_events",
            description="Poll disaster alert feeds (GDACS, USGS, FIRMS) and return new events.",
            fn=fetch_events,
            args_spec={},
        ),
        "get_weather": Tool(
            name="get_weather",
            description="Current weather + 48h precipitation forecast for an event location.",
            fn=get_weather,
            args_spec={"event": "DisasterEvent to enrich"},
        ),
        "make_map": Tool(
            name="make_map",
            description="Render an interactive situation map (folium HTML) for an event.",
            fn=make_map,
            args_spec={"event": "DisasterEvent to plot"},
        ),
        "compose_report": Tool(
            name="compose_report",
            description="Compose a bilingual first-hour SITREP for the event.",
            fn=compose_report,
            args_spec={
                "event": "DisasterEvent",
                "weather_lines": "Weather bullet lines",
                "context_lines": "Context bullet lines",
                "map_path": "Path of the rendered map HTML",
            },
        ),
        "send_notification": Tool(
            name="send_notification",
            description="Push the SITREP headline and map to Telegram (if configured).",
            fn=send_notification,
            args_spec={
                "headline_en": "English headline",
                "headline_hi": "Hindi headline",
                "report_path": "SITREP file path",
                "map_path": "Map HTML path",
            },
        ),
    }
