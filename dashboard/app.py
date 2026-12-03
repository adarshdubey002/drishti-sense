"""Drishti Sense mini-dashboard (Flask).

Serves generated SITREPs and maps from the outputs directory.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

from flask import Flask, abort, jsonify, render_template

from drishti_sense.config import settings

app = Flask(__name__)


def _sitrep_dir() -> Path:
    return settings.output_dir / "sitreps"


def _map_dir() -> Path:
    return settings.output_dir / "maps"


def _output_file(directory: Path, name: str) -> Path:
    """Resolve a generated output by basename only; reject traversal attempts."""
    if not name or name in {".", ".."} or Path(name).name != name:
        abort(404)
    root = directory.resolve()
    candidate = (root / name).resolve()
    if candidate.parent != root or not candidate.is_file():
        abort(404)
    return candidate


@app.get("/")
def index():
    reports = sorted(_sitrep_dir().glob("*.md"), reverse=True)
    events = []
    for event_file in sorted(_sitrep_dir().glob("*_event.json"), reverse=True):
        try:
            events.append(json.loads(event_file.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return render_template(
        "index.html",
        reports=[r.name for r in reports[:50]],
        events=events[:50],
    )


@app.get("/report/<name>")
def report(name: str):
    path = _output_file(_sitrep_dir(), name)
    content = html.escape(path.read_text(encoding="utf-8"))
    return (
        "<!doctype html><html lang='en'><meta charset='utf-8'>"
        "<title>Drishti Sense SITREP</title>"
        "<body><pre style='white-space:pre-wrap;font-size:15px'>"
        f"{content}</pre></body></html>"
    )


@app.get("/maps/<name>")
def map_view(name: str):
    path = _output_file(_map_dir(), name)
    return path.read_text(encoding="utf-8")


@app.get("/api/events")
def api_events():
    events = []
    for event_file in _sitrep_dir().glob("*_event.json"):
        try:
            events.append(json.loads(event_file.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return jsonify(events)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
