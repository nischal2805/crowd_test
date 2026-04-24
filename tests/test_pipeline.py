import numpy as np
import pytest
from unittest.mock import MagicMock, patch

BASE_CFG = {
    "stream": {"source": 0, "width": 1280, "height": 720, "fps_limit": 15, "display": False},
    "detection": {
        "model_pose": "yolov8n-pose.pt",
        "confidence": 0.4,
        "device": "cpu",
        "tracker": "bytetrack.yaml",
    },
    "fall_detection": {
        "aspect_ratio_threshold": 1.3,
        "vertical_angle_threshold": 60,
        "head_below_hip": True,
        "confirmation_frames": 8,
    },
    "density": {"grid_rows": 3, "grid_cols": 3},
    "api": {
        "backend_url": "http://localhost:8000",
        "crowd_post_interval_seconds": 2,
        "alert_cooldown_seconds": 10,
    },
}


def make_mock_results(num_persons=2):
    """Synthetic ultralytics Results-like object with upright persons."""
    ids = np.array([float(i + 1) for i in range(num_persons)])
    bboxes = np.array(
        [[100 + i * 50, 100, 200 + i * 50, 400] for i in range(num_persons)],
        dtype=float,
    )
    confs = np.array([0.8] * num_persons)

    kp_data = np.zeros((num_persons, 17, 3), dtype=float)
    kp_data[:, :, 2] = 0.9
    for i in range(num_persons):
        kp_data[i, 5]  = [150 + i * 50, 180, 0.9]   # left shoulder
        kp_data[i, 6]  = [170 + i * 50, 180, 0.9]   # right shoulder
        kp_data[i, 11] = [150 + i * 50, 360, 0.9]   # left hip
        kp_data[i, 12] = [170 + i * 50, 360, 0.9]   # right hip
        kp_data[i, 0]  = [160 + i * 50, 100, 0.9]   # nose (above hips)

    boxes = MagicMock()
    boxes.id = ids
    boxes.xyxy = bboxes
    boxes.conf = confs

    keypoints = MagicMock()
    keypoints.data = kp_data

    result = MagicMock()
    result.boxes = boxes
    result.keypoints = keypoints
    return [result]


def make_pipeline():
    with patch("detection.pipeline.YOLO"), patch("detection.pipeline.cv2") as mock_cv2:
        mock_cv2.VideoCapture.return_value.isOpened.return_value = True
        from detection.pipeline import Pipeline
        p = Pipeline(BASE_CFG)
        p.api_client = MagicMock()
        return p


@patch("detection.pipeline.cv2")
@patch("detection.pipeline.YOLO")
def test_pipeline_opens_stream(mock_yolo, mock_cv2):
    mock_cv2.VideoCapture.return_value.isOpened.return_value = True
    from detection.pipeline import Pipeline
    Pipeline(BASE_CFG)
    mock_cv2.VideoCapture.assert_called_once_with(0)


@patch("detection.pipeline.cv2")
@patch("detection.pipeline.YOLO")
def test_process_frame_returns_crowd_count(mock_yolo, mock_cv2):
    mock_cv2.VideoCapture.return_value.isOpened.return_value = True
    from detection.pipeline import Pipeline
    p = Pipeline(BASE_CFG)
    p.model = MagicMock()
    p.model.track.return_value = make_mock_results(num_persons=3)
    p.api_client = MagicMock()

    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    count = p.process_frame(frame)
    assert count == 3


@patch("detection.pipeline.cv2")
@patch("detection.pipeline.YOLO")
def test_process_frame_no_detections_returns_zero(mock_yolo, mock_cv2):
    mock_cv2.VideoCapture.return_value.isOpened.return_value = True
    from detection.pipeline import Pipeline
    p = Pipeline(BASE_CFG)

    no_result = MagicMock()
    no_result.boxes.id = None
    p.model = MagicMock()
    p.model.track.return_value = [no_result]
    p.api_client = MagicMock()

    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    count = p.process_frame(frame)
    assert count == 0


@patch("detection.pipeline.cv2")
@patch("detection.pipeline.YOLO")
def test_process_frame_calls_update_crowd(mock_yolo, mock_cv2):
    mock_cv2.VideoCapture.return_value.isOpened.return_value = True
    from detection.pipeline import Pipeline
    p = Pipeline(BASE_CFG)
    p.model = MagicMock()
    p.model.track.return_value = make_mock_results(num_persons=2)
    p.api_client = MagicMock()

    p.process_frame(np.zeros((720, 1280, 3), dtype=np.uint8))
    p.api_client.update_crowd.assert_called_once()
    args = p.api_client.update_crowd.call_args[0]
    assert args[0] == 2   # crowd_count


@patch("detection.pipeline.cv2")
@patch("detection.pipeline.YOLO")
def test_stream_open_failure_raises(mock_yolo, mock_cv2):
    mock_cv2.VideoCapture.return_value.isOpened.return_value = False
    from detection.pipeline import Pipeline
    with pytest.raises(RuntimeError, match="Could not open stream"):
        Pipeline(BASE_CFG)
