from drishti_sense.models import DisasterEvent, calculate_priority, classify_priority


def test_disaster_event_creation():
    event = DisasterEvent(
        source="gdacs",
        event_type="WF",
        external_id="gdacs:WF:12345:1",
        title="Forest fire in India",
        country="India",
        lat=22.5,
        lon=78.5,
    )

    assert event.source == "gdacs"
    assert event.event_type == "WF"
    assert event.country == "India"
    assert event.lat == 22.5


def test_disaster_event_key():
    event = DisasterEvent(
        source="usgs",
        event_type="EQ",
        external_id="usgs:EQ:abc123",
        title="Earthquake",
    )

    assert event.key == "usgs:EQ:abc123"


def test_disaster_event_to_dict():
    event = DisasterEvent(
        source="gdacs",
        event_type="FL",
        external_id="gdacs:FL:123:1",
        title="Flood in India",
    )

    data = event.to_dict()

    assert data["source"] == "gdacs"
    assert data["title"] == "Flood in India"
    assert "lat" in data
    from drishti_sense.models import calculate_priority


def test_red_alert_has_higher_priority_than_green():
    red_event = DisasterEvent(
        source="gdacs",
        event_type="FL",
        external_id="red-1",
        title="Severe flood",
        alert_level="Red",
        severity_text="High severity",
    )

    green_event = DisasterEvent(
        source="gdacs",
        event_type="FL",
        external_id="green-1",
        title="Minor flood",
        alert_level="Green",
    )

    assert calculate_priority(red_event) > calculate_priority(green_event)


def test_priority_score_is_bounded():
    event = DisasterEvent(
        source="gdacs",
        event_type="FL",
        external_id="test-1",
        title="Flood",
        alert_level="Red",
        severity_text="High",
    )

    score = calculate_priority(event)

    assert 0 <= score <= 100
def test_classify_priority():
    assert classify_priority(10) == "Low"
    assert classify_priority(30) == "Moderate"
    assert classify_priority(50) == "High"
    assert classify_priority(75) == "Critical"