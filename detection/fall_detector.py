import math
import time
from typing import Dict

import numpy as np

NOSE = 0
LEFT_SHOULDER = 5
RIGHT_SHOULDER = 6
LEFT_HIP = 11
RIGHT_HIP = 12

_REQUIRED_KP = [NOSE, LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP]

# Scan for stale entries every N update() calls to avoid O(n) work every frame.
_EVICT_EVERY = 500


class FallDetector:
    def __init__(
        self,
        aspect_ratio_threshold: float = 1.3,
        vertical_angle_threshold: float = 60.0,
        head_below_hip: bool = True,
        confirmation_frames: int = 8,
        keypoint_conf_threshold: float = 0.3,
        alert_cooldown_seconds: float = 10.0,
    ):
        self.aspect_ratio_threshold = aspect_ratio_threshold
        self.vertical_angle_threshold = vertical_angle_threshold
        self.head_below_hip = head_below_hip
        self.confirmation_frames = confirmation_frames
        self.kp_conf_threshold = keypoint_conf_threshold
        self.cooldown = alert_cooldown_seconds
        self._counters: Dict[str, int] = {}
        self._last_alert: Dict[str, float] = {}
        self._update_count = 0

    def update(self, person_id: str, bbox: list, keypoints: np.ndarray) -> bool:
        """
        Call once per frame per tracked person.
        Returns True when a fall is confirmed (fires once per cooldown window).

        bbox: [x1, y1, x2, y2]
        keypoints: (17, 3) float array — (x, y, conf) per COCO keypoint
        """
        if self._check_conditions(bbox, keypoints):
            self._counters[person_id] = self._counters.get(person_id, 0) + 1
        else:
            # Pop rather than set-to-zero: no value in keeping a zero-count entry
            # in memory for persons who are no longer falling.
            self._counters.pop(person_id, None)

        if self._counters.get(person_id, 0) >= self.confirmation_frames:
            now = time.time()
            if now - self._last_alert.get(person_id, 0.0) >= self.cooldown:
                self._last_alert[person_id] = now
                self._counters.pop(person_id, None)
                return True

        self._update_count += 1
        if self._update_count % _EVICT_EVERY == 0:
            self._evict_stale()

        return False

    def _evict_stale(self) -> None:
        """Remove last_alert entries whose cooldown has long expired."""
        now = time.time()
        # Keep an entry only while it could still suppress a duplicate alert.
        # Use 3× cooldown as a comfortable margin.
        cutoff = now - self.cooldown * 3
        stale = [pid for pid, t in self._last_alert.items() if t < cutoff]
        for pid in stale:
            self._last_alert.pop(pid, None)
            self._counters.pop(pid, None)

    def _check_conditions(self, bbox: list, keypoints: np.ndarray) -> bool:
        # YOLO must return (17, 3) — (x, y, conf) per keypoint.
        # Older model variants return (17, 2) without confidence; shapes can also
        # differ on edge-case frames.  Skip rather than crash.
        if keypoints.ndim != 2 or keypoints.shape[0] < 13 or keypoints.shape[1] < 3:
            return False

        x1, y1, x2, y2 = bbox
        w = x2 - x1
        h = y2 - y1
        if h <= 0:
            return False

        # Condition 1: bounding box is horizontal (fallen person is wide)
        if (w / h) <= self.aspect_ratio_threshold:
            return False

        # Skip if any required keypoint has low confidence
        if any(keypoints[i, 2] < self.kp_conf_threshold for i in _REQUIRED_KP):
            return False

        nose_y = keypoints[NOSE, 1]
        ls_x, ls_y = keypoints[LEFT_SHOULDER, 0], keypoints[LEFT_SHOULDER, 1]
        rs_x, rs_y = keypoints[RIGHT_SHOULDER, 0], keypoints[RIGHT_SHOULDER, 1]
        lh_x, lh_y = keypoints[LEFT_HIP, 0], keypoints[LEFT_HIP, 1]
        rh_x, rh_y = keypoints[RIGHT_HIP, 0], keypoints[RIGHT_HIP, 1]
        hip_mid_y = (lh_y + rh_y) / 2.0

        # Condition 2: head is below hips (y increases downward in image coords)
        if self.head_below_hip and nose_y <= hip_mid_y:
            return False

        # Condition 3: shoulder line angle from vertical exceeds threshold
        dx = ls_x - rs_x
        dy = ls_y - rs_y
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            return False
        angle = math.degrees(math.atan2(abs(dx), abs(dy)))
        if angle <= self.vertical_angle_threshold:
            return False

        return True
