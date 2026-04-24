from unittest.mock import MagicMock, patch

import pytest
from api.client import CrowdAPIClient


@pytest.fixture
def client():
    return CrowdAPIClient(backend_url="http://localhost:8000", post_interval=0.1, alert_cooldown=5)


def test_post_crowd_calls_correct_url(client):
    with patch("api.client.requests.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        client._post_crowd({
            "timestamp": "2026-04-24T10:00:00Z",
            "crowd_count": 5,
            "density_grid": [[1, 0, 0], [0, 0, 0], [0, 0, 0]],
            "frame_width": 1280,
            "frame_height": 720,
        })
        mock_post.assert_called_once()
        assert "crowd-data" in mock_post.call_args[0][0]


def test_post_alert_calls_correct_url(client):
    with patch("api.client.requests.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        client.post_alert(person_id="track_1", bbox=[100, 200, 300, 400], confidence=0.9)
        mock_post.assert_called_once()
        assert "alerts" in mock_post.call_args[0][0]


def test_alert_cooldown_prevents_duplicate(client):
    with patch("api.client.requests.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        client.post_alert("p1", [0, 0, 100, 100], 0.9)
        client.post_alert("p1", [0, 0, 100, 100], 0.9)   # within cooldown
        assert mock_post.call_count == 1


def test_alert_cooldown_different_persons(client):
    with patch("api.client.requests.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        client.post_alert("p1", [0, 0, 100, 100], 0.9)
        client.post_alert("p2", [0, 0, 100, 100], 0.8)   # different person — should fire
        assert mock_post.call_count == 2


def test_post_error_does_not_raise(client):
    with patch("api.client.requests.post", side_effect=Exception("network error")):
        client._post_crowd({
            "timestamp": "t",
            "crowd_count": 0,
            "density_grid": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
            "frame_width": 1280,
            "frame_height": 720,
        })   # must not raise


def test_update_crowd_enqueues_data(client):
    client.update_crowd(
        crowd_count=3,
        density_grid=[[1, 0, 0], [0, 0, 0], [0, 0, 0]],
        frame_w=1280,
        frame_h=720,
    )
    assert not client._queue.empty()


def test_queue_drops_oldest_when_full():
    c = CrowdAPIClient("http://localhost:8000", post_interval=999, alert_cooldown=5)
    for i in range(60):
        c.update_crowd(i, [[0, 0, 0], [0, 0, 0], [0, 0, 0]], 1280, 720)
    assert c._queue.qsize() <= 50
