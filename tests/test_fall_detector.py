import numpy as np
import pytest
from detection.fall_detector import FallDetector

NOSE, LS, RS, LH, RH = 0, 5, 6, 11, 12


def make_kp(nose_y, ls_x, ls_y, rs_x, rs_y, lh_x, lh_y, rh_x, rh_y, conf=0.9):
    kp = np.zeros((17, 3), dtype=float)
    kp[NOSE] = [320, nose_y, conf]
    kp[LS] = [ls_x, ls_y, conf]
    kp[RS] = [rs_x, rs_y, conf]
    kp[LH] = [lh_x, lh_y, conf]
    kp[RH] = [rh_x, rh_y, conf]
    return kp


def upright_kp():
    # Shoulders at y=200, hips at y=400, nose at y=100 (above hips)
    return make_kp(
        nose_y=100,
        ls_x=300, ls_y=200, rs_x=340, rs_y=200,
        lh_x=305, lh_y=400, rh_x=335, rh_y=400,
    )


def fallen_kp():
    # Nose at y=350 > hip_mid_y=322; shoulders spread horizontally
    return make_kp(
        nose_y=350,
        ls_x=100, ls_y=300, rs_x=400, rs_y=310,
        lh_x=200, lh_y=320, rh_x=350, rh_y=325,
    )


def upright_bbox():
    return [290.0, 80.0, 360.0, 450.0]   # w=70, h=370 → ratio≈0.19


def fallen_bbox():
    return [50.0, 280.0, 450.0, 360.0]   # w=400, h=80 → ratio=5.0


def test_no_fall_on_upright():
    fd = FallDetector(confirmation_frames=3)
    for _ in range(5):
        result = fd.update("p1", upright_bbox(), upright_kp())
    assert result is False


def test_fall_confirmed_after_confirmation_frames():
    fd = FallDetector(confirmation_frames=3)
    results = [fd.update("p1", fallen_bbox(), fallen_kp()) for _ in range(3)]
    assert results[-1] is True


def test_fall_not_fired_before_confirmation_frames():
    fd = FallDetector(confirmation_frames=5)
    results = [fd.update("p1", fallen_bbox(), fallen_kp()) for _ in range(4)]
    assert all(r is False for r in results)


def test_counter_resets_on_upright_frame():
    fd = FallDetector(confirmation_frames=3)
    fd.update("p1", fallen_bbox(), fallen_kp())
    fd.update("p1", fallen_bbox(), fallen_kp())
    fd.update("p1", upright_bbox(), upright_kp())   # reset
    result = fd.update("p1", fallen_bbox(), fallen_kp())  # only 1 frame since reset
    assert result is False


def test_low_confidence_keypoints_skipped():
    fd = FallDetector(confirmation_frames=2)
    kp = fallen_kp()
    kp[:, 2] = 0.1   # all below threshold
    results = [fd.update("p1", fallen_bbox(), kp) for _ in range(3)]
    assert all(r is False for r in results)


def test_alert_cooldown_prevents_re_alert():
    fd = FallDetector(confirmation_frames=2, alert_cooldown_seconds=10)
    fd.update("p1", fallen_bbox(), fallen_kp())
    result1 = fd.update("p1", fallen_bbox(), fallen_kp())   # fires
    assert result1 is True
    result2 = fd.update("p1", fallen_bbox(), fallen_kp())   # within cooldown
    assert result2 is False


def test_independent_tracking_per_person():
    fd = FallDetector(confirmation_frames=3)
    for _ in range(3):
        fd.update("p1", fallen_bbox(), fallen_kp())
    for _ in range(3):
        fd.update("p2", upright_bbox(), upright_kp())
    assert fd._counters.get("p2", 0) == 0


def test_zero_height_bbox_ignored():
    fd = FallDetector(confirmation_frames=2)
    kp = fallen_kp()
    result = fd.update("p1", [0.0, 100.0, 400.0, 100.0], kp)  # h=0
    assert result is False
