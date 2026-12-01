"""Independent Failure Oracle.

Given a run's telemetry (and optionally collision events, other-actor traces,
and a CARLA map), detect and classify failure events. All detectors here are
pure functions over data, so the oracle is deterministic and offline-testable.
"""
from __future__ import annotations

import csv
import json
import math
import os


def load_telemetry(csv_path: str) -> list[dict]:
    with open(csv_path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------- individual detectors ----------

def detect_collisions(collision_events: list[dict]) -> dict:
    """Summarize collisions from sensor events."""
    if not collision_events:
        return {"collision": False, "count": 0, "events": []}
    return {
        "collision": True,
        "count": len(collision_events),
        "first_frame": collision_events[0].get("frame"),
        "max_impulse": max(e.get("impulse", 0.0) for e in collision_events),
        "events": collision_events,
    }


def detect_offroad(telemetry: list[dict], distances_to_road: list[float] | None,
                   tol_m: float) -> dict:
    """Lane-centre distance proxy, not a road-boundary or vehicle-footprint test."""
    if not distances_to_road:
        return {"offroad": False, "evaluated": False}
    worst = max(distances_to_road)
    breach_idx = [i for i, d in enumerate(distances_to_road) if d > tol_m]
    return {
        "offroad": len(breach_idx) > 0,
        "evaluated": True,
        "max_dist_from_road_m": round(worst, 4),
        "first_offroad_tick": breach_idx[0] if breach_idx else None,
        "offroad_ticks": len(breach_idx),
    }


def _dist(ax, ay, bx, by) -> float:
    return math.hypot(ax - bx, ay - by)


def detect_near_miss(ego: list[dict], others: dict[str, list[dict]],
                     collision: bool, dist_m: float) -> dict:
    """Near-miss: min distance to any other actor below dist_m, WITHOUT a
    collision. `others` maps actor_id -> list of {x,y} aligned by tick."""
    if not others:
        return {"near_miss": False, "evaluated": False}
    min_dist = float("inf")
    min_tick = None
    n = len(ego)
    for _, trace in others.items():
        m = min(n, len(trace))
        for i in range(m):
            d = _dist(float(ego[i]["x"]), float(ego[i]["y"]),
                      float(trace[i]["x"]), float(trace[i]["y"]))
            if d < min_dist:
                min_dist, min_tick = d, i
    near = (min_dist <= dist_m) and not collision
    return {
        "near_miss": near,
        "evaluated": True,
        "min_distance_m": round(min_dist, 4),
        "min_distance_tick": min_tick,
    }


def detect_stuck(telemetry: list[dict], speed_thresh: float,
                 window: int, after_tick: int) -> dict:
    """Stuck if speed stays below threshold for `window` consecutive ticks,
    ignoring the first `after_tick` ticks (spawn/settling)."""
    run = 0
    for i, row in enumerate(telemetry):
        if i < after_tick:
            continue
        if float(row["speed_mps"]) < speed_thresh:
            run += 1
            if run >= window:
                return {"stuck": True, "evaluated": True, "stuck_from_tick": i - window + 1}
        else:
            run = 0
    return {"stuck": False, "evaluated": len(telemetry) >= after_tick + window,
            "required_ticks": after_tick + window}


# ---------- top-level evaluation ----------

def evaluate(telemetry: list[dict], cfg: dict,
             collision_events: list[dict] | None = None,
             distances_to_road: list[float] | None = None,
             others: dict[str, list[dict]] | None = None) -> dict:
    """Run all detectors and produce a combined verdict."""
    try:
        if not telemetry:
            raise ValueError("empty telemetry")
        timed = any("sim_time_s" in row for row in telemetry)
        previous_time = None
        for row in telemetry:
            for key in ("x", "y", "speed_mps"):
                if not math.isfinite(float(row[key])):
                    raise ValueError(f"non-finite telemetry: {key}")
            if timed:
                current_time = float(row["sim_time_s"])
                if (not math.isfinite(current_time)
                        or (previous_time is not None and current_time <= previous_time)):
                    raise ValueError("invalid simulation timestamps")
                previous_time = current_time
        for key in ("offroad_tol_m", "nearmiss_dist_m", "stuck_speed_mps"):
            if not math.isfinite(float(cfg[key])) or cfg[key] < 0:
                raise ValueError(f"invalid oracle threshold: {key}")
        if (not isinstance(cfg["stuck_window_ticks"], int) or cfg["stuck_window_ticks"] <= 0
                or not isinstance(cfg["stuck_after_tick"], int) or cfg["stuck_after_tick"] < 0):
            raise ValueError("invalid stuck window")
        if distances_to_road is not None:
            if len(distances_to_road) != len(telemetry):
                raise ValueError("road-distance trace length mismatch")
            if any(not math.isfinite(float(d)) or float(d) < 0 for d in distances_to_road):
                raise ValueError("invalid road-distance sample")
        for event in collision_events or []:
            if not math.isfinite(float(event["impulse"])) or float(event["impulse"]) < 0:
                raise ValueError("invalid collision impulse")
        for trace in (others or {}).values():
            if len(trace) != len(telemetry):
                raise ValueError("other-actor trace length mismatch")
            if any(not math.isfinite(float(row[k])) for row in trace for k in ("x", "y")):
                raise ValueError("invalid other-actor position")
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        return {"verdict": "INVALID", "category": "invalid_evidence", "critical": None,
                "reason": str(exc), "n_ticks": len(telemetry)}
    collision_evaluated = collision_events is not None
    collision_events = collision_events or []
    coll = detect_collisions(collision_events)
    coll["evaluated"] = collision_evaluated
    offr = detect_offroad(telemetry, distances_to_road, cfg["offroad_tol_m"])
    near = detect_near_miss(telemetry, others or {}, coll["collision"],
                            cfg["nearmiss_dist_m"])
    stuck = detect_stuck(telemetry, cfg["stuck_speed_mps"],
                         cfg["stuck_window_ticks"], cfg["stuck_after_tick"])

    failure = coll["collision"] or offr.get("offroad", False) or stuck["stuck"]
    critical = failure or near.get("near_miss", False)

    if coll["collision"]:
        category = "collision"
    elif offr.get("offroad"):
        category = "offroad"
    elif stuck["stuck"]:
        category = "stuck"
    elif near.get("near_miss"):
        category = "near_miss"
    else:
        category = "nominal"

    return {
        "verdict": "FAIL" if failure else (
            "PASS" if collision_evaluated and offr["evaluated"] else "INCONCLUSIVE"),
        "critical": critical,
        "category": category,
        "collision": coll,
        "offroad": offr,
        "near_miss": near,
        "stuck": stuck,
        "n_ticks": len(telemetry),
    }


def write_oracle(run_path: str, report: dict, filename: str = "oracle.json") -> str:
    out = os.path.join(run_path, filename)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    return out
