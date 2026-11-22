"""Drishti Sense mini-dashboard (Flask).

Serves generated SITREPs and maps from the outputs directory:

    cd drishti-sense
    python dashboard/app.py            # http://localhost:5050

Endpoints:
    /              latest SITREP list
    /report/<file> rendered SITREP markdown (as <pre> HTML)
    /maps/<file>   situation map HTML
    /api/events    JSON of all processed events
"""
from __future__ import annotations

import json
from pathlib import Path

from flask import Flask, abort, jsonify, render_template

from drishti_sense.config import settings

app = Flask(__name__)


def _sitrep_dir() -> Path:
    return settings.output_dir / "sitreps"


def _map_dir() -> Path:
    return settings.output_dir / "maps"


@app.get("/")
def index():
    reports = sorted(_sitrep_dir().glob("*_*.md"), reverse=True)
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
    path = _sitrep_dir() / name
    if not path.exists():
        abort(404)
    return f"<html><body><pre style='white-space:pre-wrap;font-size:15px'>{path.read_text(encoding='utf-8')}</pre></body></html>"


@app.get("/maps/<name>")
def map_view(name: str):
    path = _map_dir() / name
    if not path.exists():
        abort(404)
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
    app.run(host="127.0.0.1", port=5050, debug=True)
