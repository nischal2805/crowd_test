import numpy as np
from detection.utils import bbox_to_zone, build_density_grid, draw_detections


def test_bbox_to_zone_top_left():
    zone = bbox_to_zone(0, 0, 100, 80, frame_w=1280, frame_h=720, rows=3, cols=3)
    assert zone == (0, 0)


def test_bbox_to_zone_center():
    # center bbox → center of grid (1, 1)
    zone = bbox_to_zone(590, 310, 690, 410, frame_w=1280, frame_h=720, rows=3, cols=3)
    assert zone == (1, 1)


def test_bbox_to_zone_bottom_right():
    zone = bbox_to_zone(1200, 680, 1280, 720, frame_w=1280, frame_h=720, rows=3, cols=3)
    assert zone == (2, 2)


def test_bbox_to_zone_clamps_to_bounds():
    # bbox outside frame — should clamp to last cell
    zone = bbox_to_zone(1280, 720, 1400, 800, frame_w=1280, frame_h=720, rows=3, cols=3)
    assert zone == (2, 2)


def test_build_density_grid_counts():
    zones = [(0, 0), (0, 0), (1, 2), (2, 1)]
    grid = build_density_grid(zones, rows=3, cols=3)
    assert grid[0][0] == 2
    assert grid[1][2] == 1
    assert grid[2][1] == 1
    assert grid[1][1] == 0


def test_build_density_grid_empty():
    grid = build_density_grid([], rows=3, cols=3)
    assert len(grid) == 3
    assert len(grid[0]) == 3
    assert all(v == 0 for row in grid for v in row)


def test_draw_detections_returns_annotated_frame():
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    detections = [{"bbox": [100, 100, 200, 200], "person_id": "1", "fall": False}]
    result = draw_detections(frame, detections)
    assert result.shape == frame.shape
    # annotated frame must differ from blank input
    assert not np.array_equal(result, frame)


def test_draw_detections_fall_marks_red():
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    detections = [{"bbox": [100, 100, 300, 200], "person_id": "2", "fall": True}]
    result = draw_detections(frame, detections)
    # Red channel should have non-zero values from the red bbox
    assert result[:, :, 2].max() > 0


def test_draw_detections_empty_list():
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    result = draw_detections(frame, [])
    assert np.array_equal(result, frame)
