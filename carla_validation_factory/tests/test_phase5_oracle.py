"""Offline tests for the independent failure oracle. No CARLA needed."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.oracle.oracle import (
    detect_collisions, detect_offroad, detect_near_miss, detect_stuck, evaluate,
)

CFG = {
    "offroad_tol_m": 2.0, "nearmiss_dist_m": 2.0,
    "stuck_speed_mps": 0.1, "stuck_window_ticks": 5, "stuck_after_tick": 2,
}


def _telem(n, speed=5.0, x0=0.0):
    return [{"x": str(x0 + i), "y": "0", "yaw_deg": "0",
             "speed_mps": str(speed)} for i in range(n)]


def test_no_events_is_pass():
    r = evaluate(_telem(50), CFG, collision_events=[],
                 distances_to_road=[0.1] * 50)
    assert r["verdict"] == "PASS"
    assert r["category"] == "nominal"


def test_collision_detected():
    r = detect_collisions([{"frame": 10, "impulse": 500.0, "other_type": "static"}])
    assert r["collision"] is True and r["count"] == 1


def test_collision_makes_fail():
    r = evaluate(_telem(50), CFG,
                 collision_events=[{"frame": 5, "impulse": 100.0}],
                 distances_to_road=[0.1] * 50)
    assert r["verdict"] == "FAIL" and r["category"] == "collision"


def test_offroad_detected():
    dists = [0.1] * 30 + [5.0] * 20     # goes off road at tick 30
    r = detect_offroad(_telem(50), dists, tol_m=2.0)
    assert r["offroad"] is True and r["first_offroad_tick"] == 30


def test_offroad_makes_fail():
    dists = [0.1] * 30 + [5.0] * 20
    r = evaluate(_telem(50), CFG, collision_events=[], distances_to_road=dists)
    assert r["verdict"] == "FAIL" and r["category"] == "offroad"


def test_stuck_detected():
    telem = _telem(20, speed=0.0)       # never moves
    r = detect_stuck(telem, 0.1, 5, 2)
    assert r["stuck"] is True


def test_near_miss_without_collision():
    ego = _telem(10, x0=0.0)                       # ego at x=0..9
    others = {"a": [{"x": str(i + 1.0), "y": "0"} for i in range(10)]}  # 1 m away
    r = detect_near_miss(ego, others, collision=False, dist_m=2.0)
    assert r["near_miss"] is True
    assert r["min_distance_m"] <= 2.0


def test_near_miss_suppressed_by_collision():
    ego = _telem(10)
    others = {"a": [{"x": str(i + 1.0), "y": "0"} for i in range(10)]}
    r = detect_near_miss(ego, others, collision=True, dist_m=2.0)
    assert r["near_miss"] is False        # a contact is a collision, not a near-miss