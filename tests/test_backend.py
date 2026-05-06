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
    yield TestClient(app)
    # Guaranteed teardown: clears state even when a test raises mid-execution.
    _crowd_history.clear()
    _alerts.clear()


# ── basic CRUD ────────────────────────────────────────────────────────────────

def test_status(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_post_crowd_data(client):
    r = client.post("/api/crowd-data", json=CROWD_PAYLOAD)
    assert r.status_code == 200
    assert r.json() == {"ok": True}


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
    assert r.json() == {"ok": True}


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


# ── analytics ─────────────────────────────────────────────────────────────────

def test_analytics_requires_two_samples(client):
    # Zero samples
    r = client.get("/api/analytics")
    assert r.status_code == 404

    # One sample is still not enough
    client.post("/api/crowd-data", json=CROWD_PAYLOAD)
    r = client.get("/api/analytics")
    assert r.status_code == 404


def test_analytics_response_shape(client):
    for i in range(3):
        p = CROWD_PAYLOAD.copy()
        p["crowd_count"] = i + 1
        client.post("/api/crowd-data", json=p)
    r = client.get("/api/analytics")
    assert r.status_code == 200
    data = r.json()
    for key in ("current_count", "expected_count", "trend", "congestion_score",
                "crush_risk_index", "risk_level", "recent_counts"):
        assert key in data, f"missing key: {key}"
    assert data["risk_level"] in ("LOW", "MODERATE", "HIGH", "CRITICAL")
    assert 0 <= data["crush_risk_index"] <= 100
    assert 0 <= data["congestion_score"] <= 100


def test_analytics_positive_trend(client):
    for count in [1, 2, 3, 4, 5]:
        p = CROWD_PAYLOAD.copy()
        p["crowd_count"] = count
        client.post("/api/crowd-data", json=p)
    data = client.get("/api/analytics").json()
    assert data["trend"] > 0
    assert data["current_count"] == 5


def test_analytics_negative_trend_raises_risk(client):
    # Decreasing crowd is still a crush risk (stampede / sudden dispersal).
    # After the abs(slope) fix, crush_risk_index must be > 0.
    for count in [10, 8, 6, 4, 2]:
        p = CROWD_PAYLOAD.copy()
        p["crowd_count"] = count
        client.post("/api/crowd-data", json=p)
    data = client.get("/api/analytics").json()
    assert data["trend"] < 0
    assert data["crush_risk_index"] > 0


def test_analytics_high_crowd_gives_elevated_risk(client):
    # Rapidly growing crowd (strong positive trend + high count) must reach HIGH.
    # Flat crowd of 25 with zero trend scores ~51 (MODERATE); we need slope too.
    for count in [5, 10, 15, 20, 25]:
        p = CROWD_PAYLOAD.copy()
        p["crowd_count"] = count
        client.post("/api/crowd-data", json=p)
    data = client.get("/api/analytics").json()
    assert data["risk_level"] in ("HIGH", "CRITICAL")


# ── model validation (new validators) ────────────────────────────────────────

def test_invalid_density_grid_rejected(client):
    p = CROWD_PAYLOAD.copy()
    p["density_grid"] = []
    assert client.post("/api/crowd-data", json=p).status_code == 422


def test_jagged_density_grid_rejected(client):
    p = CROWD_PAYLOAD.copy()
    p["density_grid"] = [[1, 2], [3]]
    assert client.post("/api/crowd-data", json=p).status_code == 422


def test_negative_density_grid_rejected(client):
    p = CROWD_PAYLOAD.copy()
    p["density_grid"] = [[1, -1, 0], [0, 0, 0], [0, 0, 0]]
    assert client.post("/api/crowd-data", json=p).status_code == 422


def test_invalid_bbox_length_rejected(client):
    p = ALERT_PAYLOAD.copy()
    p["bbox"] = [100.0, 200.0, 300.0]  # only 3 elements
    assert client.post("/api/alerts", json=p).status_code == 422


def test_invalid_confidence_rejected(client):
    p = ALERT_PAYLOAD.copy()
    p["confidence"] = 1.5  # > 1.0
    assert client.post("/api/alerts", json=p).status_code == 422
