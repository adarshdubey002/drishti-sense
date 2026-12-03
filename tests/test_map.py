from pathlib import Path

import pytest

from drishti_sense.models import DisasterEvent
from drishti_sense.viz.map import render_event_map


def _event(**overrides):
    values = {
        "source": "usgs",
        "event_type": "EQ",
        "external_id": "usgs:EQ:test",
        "title": '<img src=x onerror="alert(1)">',
        "lat": 22.5,
        "lon": 78.5,
        "report_url": "https://example.org/event",
    }
    values.update(overrides)
    return DisasterEvent(**values)


def test_map_escapes_untrusted_popup_text(tmp_path: Path):
    output = render_event_map(_event(), tmp_path / "map.html")
    html = output.read_text(encoding="utf-8")

    assert "&lt;img" in html
    assert 'onerror="alert(1)"' not in html


@pytest.mark.parametrize(
    ("lat", "lon"),
    [(91, 0), (-91, 0), (0, 181), (0, -181)],
)
def test_map_rejects_out_of_range_coordinates(tmp_path: Path, lat: float, lon: float):
    with pytest.raises(ValueError, match="Invalid event coordinates"):
        render_event_map(_event(lat=lat, lon=lon), tmp_path / "map.html")
