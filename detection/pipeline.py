import logging
import os
import time
import sys
from typing import List, Tuple
from pathlib import Path

import cv2
import numpy as np
import yaml
from ultralytics import YOLO

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api.client import CrowdAPIClient
from detection.fall_detector import FallDetector
from detection.utils import bbox_to_zone, build_density_grid, draw_detections

logger = logging.getLogger(__name__)


class Pipeline:
    _SOURCE_FILE = ".stream_source"

    def __init__(self, cfg: dict):
        stream_cfg = cfg["stream"]
        det_cfg = cfg["detection"]
        fall_cfg = cfg["fall_detection"]
        density_cfg = cfg["density"]
        api_cfg = cfg["api"]

        self.source = stream_cfg["source"]
        self.frame_w = stream_cfg["width"]
        self.frame_h = stream_cfg["height"]
        self.fps_limit = stream_cfg.get("fps_limit", 15)
        self.display = stream_cfg.get("display", True)
        self.confidence = det_cfg["confidence"]
        self.tracker = det_cfg["tracker"]
        self.device = det_cfg["device"]
        self.grid_rows = density_cfg["grid_rows"]
        self.grid_cols = density_cfg["grid_cols"]

        logger.info("Loading YOLOv8-pose model: %s", det_cfg["model_pose"])
        self.model = YOLO(det_cfg["model_pose"])
        self._hog = cv2.HOGDescriptor()
        self._hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

        self.fall_detector = FallDetector(
            aspect_ratio_threshold=fall_cfg["aspect_ratio_threshold"],
            vertical_angle_threshold=fall_cfg["vertical_angle_threshold"],
            head_below_hip=fall_cfg["head_below_hip"],
            confirmation_frames=fall_cfg["confirmation_frames"],
        )
        self.api_client = CrowdAPIClient(
            backend_url=api_cfg["backend_url"],
            post_interval=api_cfg["crowd_post_interval_seconds"],
            alert_cooldown=api_cfg["alert_cooldown_seconds"],
        )

        self._last_detections: List[dict] = []
        self.cap = self._open_stream()
        self.api_client.update_stream_source(str(self.source))

    def _check_source_update(self) -> bool:
        """Return True if stream source changed via backend API, updating self.source."""
        try:
            with open(self._SOURCE_FILE) as f:
                new_source = f.read().strip()
            if new_source and new_source != str(self.source):
                self.source = new_source
                return True
        except FileNotFoundError:
            pass
        return False

    def _open_stream(self):
        source = int(self.source) if str(self.source).isdigit() else self.source
        # Force TCP for RTSP to avoid UDP packet-loss corrupting H264 frames
        if isinstance(source, str) and source.startswith("rtsp://"):
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
        for attempt in range(5):
            cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_w)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_h)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                logger.info("Stream opened (TCP): %s", source)
                return cap
            wait = 2 ** attempt
            logger.warning("Stream open failed (attempt %d/5), retry in %ds", attempt + 1, wait)
            time.sleep(wait)
        raise RuntimeError("Could not open stream after 5 attempts: {}".format(self.source))

    def _hog_count(self, frame: np.ndarray) -> int:
        small = cv2.resize(frame, (640, 360))
        rects, _ = self._hog.detectMultiScale(
            small, winStride=(8, 8), padding=(4, 4), scale=1.05,
        )
        return len(rects)

    def process_frame(self, frame: np.ndarray) -> int:
        """
        Run detection + tracking + fall check on one frame.
        Stores annotated detections in self._last_detections.
        Returns crowd count.
        """
        empty_grid = build_density_grid([], self.grid_rows, self.grid_cols)

        results = self.model.track(
            frame,
            persist=True,
            tracker=self.tracker,
            conf=self.confidence,
            device=self.device,
            verbose=False,
        )

        if not results or results[0].boxes.id is None:
            hog_count = self._hog_count(frame)
            self.api_client.update_crowd(hog_count, empty_grid, self.frame_w, self.frame_h, "hog")
            self._last_detections = []
            return hog_count

        boxes = results[0].boxes
        kp_data = results[0].keypoints.data
        ids = boxes.id
        bboxes = boxes.xyxy
        confs = boxes.conf

        # Handle both torch.Tensor and np.ndarray
        def _to_numpy(x):
            return x.numpy() if hasattr(x, "numpy") else np.array(x)

        ids = _to_numpy(ids)
        bboxes = _to_numpy(bboxes)
        kp_data = _to_numpy(kp_data)
        confs = _to_numpy(confs)

        zones = []
        detections_draw = []

        for i, (pid, bbox, kp) in enumerate(zip(ids, bboxes, kp_data)):
            person_id = "track_{}".format(int(pid))
            zone = bbox_to_zone(*bbox, self.frame_w, self.frame_h, self.grid_rows, self.grid_cols)
            zones.append(zone)

            fall_fired = self.fall_detector.update(person_id, bbox.tolist(), kp)
            if fall_fired:
                self.api_client.post_alert(person_id, bbox.tolist(), float(confs[i]))
                logger.warning("FALL detected: %s", person_id)

            detections_draw.append({
                "bbox": bbox.tolist(),
                "person_id": person_id,
                "fall": fall_fired,
            })

        crowd_count = len(ids)
        grid = build_density_grid(zones, self.grid_rows, self.grid_cols)
        self.api_client.update_crowd(crowd_count, grid, self.frame_w, self.frame_h, "yolo")
        self._last_detections = detections_draw
        return crowd_count

    def run(self):
        """Main loop. Press Q (or send SIGINT) to stop."""
        frame_count = 0
        t0 = time.time()
        frame_interval = 1.0 / self.fps_limit

        while True:
            # Skip one buffered frame to stay closer to live
            self.cap.grab()
            ret, frame = self.cap.read()
            if not ret:
                logger.warning("Frame read failed — attempting reconnect...")
                self.cap.release()
                try:
                    self.cap = self._open_stream()
                    frame_count = 0
                    t0 = time.time()
                except RuntimeError:
                    logger.error("Reconnect failed — stopping pipeline")
                    break
                continue

            t_start = time.time()
            count = self.process_frame(frame)
            frame_count += 1

            if frame_count % 30 == 0:
                fps = frame_count / (time.time() - t0)
                print("[pipeline] FPS: {:.1f} | Crowd: {}".format(fps, count))
                if self._check_source_update():
                    logger.info("Stream source changed to: %s", self.source)
                    self.cap.release()
                    self.cap = self._open_stream()
                    self.api_client.update_stream_source(str(self.source))
                    frame_count = 0
                    t0 = time.time()
                    continue

            if self.display:
                annotated = draw_detections(frame, self._last_detections)
                cv2.imshow("Crowd Monitor", annotated)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            elapsed = time.time() - t_start
            spare = frame_interval - elapsed
            if spare > 0:
                time.sleep(spare)

        self.cap.release()
        if self.display:
            cv2.destroyAllWindows()


def main():
    cfg_path = os.environ.get("CROWD_CONFIG", "config.yaml")
    with open(cfg_path) as f:
        cfg = yaml.safe_load(f)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    Pipeline(cfg).run()


if __name__ == "__main__":
    main()
