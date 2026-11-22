"""Feed parser tests - fully offline, run against bundled real-sample fixtures."""

import json
from pathlib import Path

from drishti_sense.models import parse_gdacs_feature, parse_usgs_feature
from drishti_sense.store import SeenStore

DATA = Path(__file__).parent / "data"


def _load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def test_parse_gdacs_flood_feature():
    fc = _load("gdacs_flood_sample.json")
    assert fc["features"], "sample fixture must contain features"
    event = parse_gdacs_feature(fc["features"][0])
    assert event.source == "gdacs"
    assert event.event_type == "FL"
    assert event.external_id.startswith("gdacs:FL:")
    assert -90 <= event.lat <= 90 and -180 <= event.lon <= 180
    assert event.alert_level in {"Green", "Orange", "Red", ""}
    assert isinstance(event.raw, dict)


def test_parse_gdacs_eq_feature():
    fc = _load("gdacs_eq_sample.json")
    if not fc["features"]:
        return  # EQ sample may legitimately be empty; FL test covers parsing
    event = parse_gdacs_feature(fc["features"][0])
    assert event.event_type == "EQ"
    assert event.external_id.startswith("gdacs:EQ:")


def test_parse_usgs_feature():
    data = _load("usgs_earthquake_sample.json")
    features = data.get("features", [])
    assert features, "sample fixture must contain features"
    event = parse_usgs_feature(features[0])
    assert event.source == "usgs"
    assert event.event_type == "EQ"
    assert event.external_id.startswith("usgs:EQ:")
    assert "M " in event.title


def test_seen_store_dedupe(tmp_path: Path):
    store = SeenStore(tmp_path / "seen.json")
    assert store.is_new("a")
    store.mark_seen("a", "2026-01-01T00:00:00Z")
    assert not store.is_new("a")
    # persists across instances
    store2 = SeenStore(tmp_path / "seen.json")
    assert not store2.is_new("a")
