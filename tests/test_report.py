"""SITREP generation tests - deterministic template must work fully offline."""

from drishti_sense.models import DisasterEvent, parse_gdacs_feature
from drishti_sense.report.template import generate


def _event() -> DisasterEvent:
    return DisasterEvent(
        source="gdacs",
        event_type="FL",
        external_id="gdacs:FL:999:1",
        title="Flood in Test Country",
        country="India",
        iso3="IND",
        lat=22.5,
        lon=79.0,
        alert_level="Orange",
        severity_text="Severity 2.5",
        started_at="2026-11-01T00:00:00Z",
        report_url="https://example.com/report",
    )


def test_sitrep_contains_bilingual_headlines():
    sitrep = generate(_event(), ["- Temperature: 30.0 degC"], ["- Alert level: Orange"], "map.html")
    assert sitrep.headline_en.startswith("Flood")
    assert sitrep.headline_hi  # Hindi headline rendered
    assert "First-Hour SITREP" in sitrep.body_markdown
    assert "Temperature: 30.0 degC" in sitrep.body_markdown
    assert "not an official warning" in sitrep.body_markdown


def test_sitrep_from_gdacs_feature_roundtrip():
    import json
    from pathlib import Path

    fixture = Path(__file__).parent / "data" / "gdacs_flood_sample.json"
    fc = json.loads(fixture.read_text(encoding="utf-8"))
    event = parse_gdacs_feature(fc["features"][0])
    sitrep = generate(event, [], [], "map.html")
    assert event.key in sitrep.to_dict()["event"]["external_id"]
