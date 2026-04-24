import pytest
from pydantic import ValidationError
from backend.models import CrowdData, AlertData


def test_crowd_data_valid():
    d = CrowdData(
        timestamp="2026-04-24T10:00:00Z",
        crowd_count=12,
        density_grid=[[2, 1, 3], [4, 0, 1], [2, 1, 0]],
        frame_width=1280,
        frame_height=720,
    )
    assert d.crowd_count == 12
    assert d.density_grid[0][0] == 2
    assert d.lat is None
    assert d.lon is None


def test_alert_data_valid():
    a = AlertData(
        timestamp="2026-04-24T10:00:01Z",
        person_id="track_42",
        alert_type="fall",
        bbox=[100.0, 200.0, 300.0, 400.0],
        confidence=0.87,
    )
    assert a.person_id == "track_42"
    assert a.lat is None
    assert a.lon is None


def test_crowd_data_rejects_negative_count():
    with pytest.raises(ValidationError):
        CrowdData(
            timestamp="2026-04-24T10:00:00Z",
            crowd_count=-1,
            density_grid=[[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            frame_width=1280,
            frame_height=720,
        )


def test_alert_data_with_gps_placeholders():
    a = AlertData(
        timestamp="t",
        person_id="p1",
        alert_type="fall",
        bbox=[0.0, 0.0, 100.0, 100.0],
        confidence=0.9,
        lat=None,
        lon=None,
    )
    assert a.lat is None
