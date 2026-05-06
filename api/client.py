import logging
import queue
import threading
import time
from datetime import datetime, timezone
from typing import Dict, List

import requests

logger = logging.getLogger(__name__)


class CrowdAPIClient:
    def __init__(
        self,
        backend_url: str,
        post_interval: float = 2.0,
        alert_cooldown: float = 10.0,
    ):
        self._url = backend_url.rstrip("/")
        self._interval = post_interval
        self._alert_cooldown = alert_cooldown
        self._queue: queue.Queue = queue.Queue(maxsize=50)
        self._alert_last: Dict[str, float] = {}
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def update_crowd(
        self,
        crowd_count: int,
        density_grid: List[List[int]],
        frame_w: int,
        frame_h: int,
        detection_source: str = "yolo",
    ):
        """Enqueue latest crowd snapshot. Drops oldest entry when queue is full."""
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "crowd_count": crowd_count,
            "density_grid": density_grid,
            "frame_width": frame_w,
            "frame_height": frame_h,
            "detection_source": detection_source,
        }
        try:
            self._queue.put_nowait(payload)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._queue.put_nowait(payload)

    def post_alert(self, person_id: str, bbox: list, confidence: float):
        """Post fall alert immediately, respecting per-person cooldown."""
        now = time.time()
        if now - self._alert_last.get(person_id, 0.0) < self._alert_cooldown:
            return
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "person_id": person_id,
            "alert_type": "fall",
            "bbox": [float(v) for v in bbox],
            "confidence": float(confidence),
        }
        # Stamp the cooldown only after a successful POST so a transient network
        # error doesn't silently lock out the person from alerting for 10 seconds.
        if self._post_alert(payload):
            self._alert_last[person_id] = now

    def update_stream_source(self, source: str) -> None:
        """Notify backend of current stream source (best-effort)."""
        try:
            requests.post(
                "{}/api/stream-source".format(self._url),
                json={"source": source},
                timeout=3,
            )
        except Exception as exc:
            logger.debug("stream source update failed: %s", exc)

    def _post_crowd(self, payload: dict):
        try:
            requests.post("{}/api/crowd-data".format(self._url), json=payload, timeout=3)
        except Exception as exc:
            logger.warning("crowd POST failed: %s", exc)

    def _post_alert(self, payload: dict) -> bool:
        try:
            requests.post("{}/api/alerts".format(self._url), json=payload, timeout=3)
            return True
        except Exception as exc:
            logger.warning("alert POST failed: %s", exc)
            return False

    def _worker(self):
        """Background thread: drains queue and POSTs at the configured interval."""
        last_post = 0.0
        while True:
            try:
                payload = self._queue.get(timeout=self._interval)
            except queue.Empty:
                payload = None
            now = time.time()
            if payload is not None and now - last_post >= self._interval:
                self._post_crowd(payload)
                last_post = now
            time.sleep(0.01)
