import pytest
from fastapi.testclient import TestClient

CROWD_PAYLOAD = {
    "timestamp": "2026-04-24T10:00:00Z",
    "crowd_count": 5,
    "density_grid": [[1, 2, 0], [0, 3, 0], [1, 0, 1]],
    "frame_width": 1280,
    "frame_height": 720,
}

ALERT_PAYLOAD = {
    "timestamp": "2026-04-24T10:00:01Z",
    "person_id": "track_1",
    "alert_type": "fall",
    "bbox": [100.0, 200.0, 300.0, 400.0],
    "confidence": 0.9,
}


@pytest.fixture
def client():
    from backend.main import app, _crowd_history, _alerts
    _crowd_history.clear()
    _alerts.clear()
    return TestClient(app)


def test_status(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_post_crowd_data(client):
    r = client.post("/api/crowd-data", json=CROWD_PAYLOAD)
    assert r.status_code == 200


def test_get_latest_crowd_data(client):
    client.post("/api/crowd-data", json=CROWD_PAYLOAD)
    r = client.get("/api/crowd-data/latest")
    assert r.status_code == 200
    assert r.json()["crowd_count"] == 5


def test_get_latest_returns_404_when_empty(client):
    r = client.get("/api/crowd-data/latest")
    assert r.status_code == 404


def test_post_alert(client):
    r = client.post("/api/alerts", json=ALERT_PAYLOAD)
    assert r.status_code == 200


def test_get_alerts(client):
    client.post("/api/alerts", json=ALERT_PAYLOAD)
    r = client.get("/api/alerts")
    assert r.status_code == 200
    alerts = r.json()
    assert isinstance(alerts, list)
    assert any(a["person_id"] == "track_1" for a in alerts)


def test_get_alerts_last_n(client):
    for i in range(5):
        p = ALERT_PAYLOAD.copy()
        p["person_id"] = f"track_{i}"
        client.post("/api/alerts", json=p)
    r = client.get("/api/alerts?last=2")
    assert len(r.json()) == 2


def test_crowd_history_maxlen(client):
    for i in range(105):
        p = CROWD_PAYLOAD.copy()
        p["crowd_count"] = i
        client.post("/api/crowd-data", json=p)
    r = client.get("/api/crowd-data/latest")
    assert r.json()["crowd_count"] == 104
