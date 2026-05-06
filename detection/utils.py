from typing import List, Tuple

import cv2
import numpy as np


def bbox_to_zone(
    x1: float, y1: float, x2: float, y2: float,
    frame_w: int, frame_h: int,
    rows: int, cols: int,
) -> Tuple[int, int]:
    """Map bbox center to (row, col) in the density grid."""
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    col = max(0, min(int(cx / frame_w * cols), cols - 1))
    row = max(0, min(int(cy / frame_h * rows), rows - 1))
    return (row, col)


def build_density_grid(zones: List[Tuple[int, int]], rows: int, cols: int) -> List[List[int]]:
    """Count persons per grid zone. zones: list of (row, col) tuples."""
    grid = [[0] * cols for _ in range(rows)]
    for r, c in zones:
        grid[r][c] += 1
    return grid


def draw_detections(frame: np.ndarray, detections: list) -> np.ndarray:
    """
    Annotate frame with bboxes, person IDs, and fall overlays.

    detections: list of dicts — keys: bbox [x1,y1,x2,y2], person_id str, fall bool
    Returns annotated copy of frame.
    """
    out = frame.copy()
    for d in detections:
        x1, y1, x2, y2 = [int(v) for v in d["bbox"]]
        color = (0, 0, 255) if d.get("fall") else (0, 255, 0)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        label = "ID:{} {}".format(d["person_id"], "FALL" if d.get("fall") else "")
        cv2.putText(out, label.strip(), (x1, max(y1 - 8, 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
    return out
