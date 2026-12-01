"""Offline tests for the tolerance-based verifier. No CARLA needed."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.replay.verifier import compare_traces, _angle_diff_deg

TOL = {
    "pos_tol_m": 0.5, "yaw_tol_deg": 5.0,
    "speed_tol_mps": 0.5, "final_pos_tol_m": 1.0,
}


def _row(x, y, yaw, speed):
    return {"x": str(x), "y": str(y), "yaw_deg": str(yaw),
            "speed_mps": str(speed)}


def test_identical_traces_pass():
    ref = [_row(i, 0, 0, i) for i in range(10)]
    cand = [_row(i, 0, 0, i) for i in range(10)]
    r = compare_traces(ref, cand, TOL)
    assert r["verdict"] == "PASS"
    assert r["metrics"]["max_pos_err_m"] == 0.0
    assert r["metrics"]["frac_ticks_within_tol"] == 1.0


def test_small_deviation_within_tol_passes():
    ref = [_row(i, 0, 0, i) for i in range(10)]
    cand = [_row(i + 0.1, 0.1, 1.0, i + 0.1) for i in range(10)]  # tiny drift
    r = compare_traces(ref, cand, TOL)
    assert r["verdict"] == "PASS"


def test_large_deviation_fails():
    ref = [_row(i, 0, 0, i) for i in range(10)]
    cand = [_row(i + 5.0, 0, 0, i) for i in range(10)]   # 5 m off
    r = compare_traces(ref, cand, TOL)
    assert r["verdict"] == "FAIL"
    assert r["metrics"]["max_pos_err_m"] >= 5.0


def test_final_position_tolerance_enforced():
    ref = [_row(i, 0, 0, 1) for i in range(10)]
    cand = [_row(i, 0, 0, 1) for i in range(9)] + [_row(11, 0, 0, 1)]  # end 2m off
    r = compare_traces(ref, cand, TOL)
    assert r["verdict"] == "FAIL"
    assert r["metrics"]["final_pos_err_m"] >= 1.0


def test_angle_diff_wraps():
    assert _angle_diff_deg(359.0, 1.0) == 2.0
    assert _angle_diff_deg(10.0, 350.0) == 20.0