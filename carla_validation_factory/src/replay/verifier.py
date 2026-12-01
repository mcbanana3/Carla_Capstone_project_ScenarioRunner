"""Tolerance-based comparison of two telemetry traces.

Loads two telemetry.csv files, aligns rows by index (both come from the
same fixed-delta config so tick counts match), computes per-tick errors,
and applies tolerances to produce a verdict plus divergence metrics.
"""
from __future__ import annotations

import csv
import json
import math
import os


def load_telemetry(csv_path: str) -> list[dict]:
    with open(csv_path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _euclid(ax, ay, bx, by) -> float:
    return math.hypot(ax - bx, ay - by)


def _angle_diff_deg(a: float, b: float) -> float:
    """Smallest absolute difference between two yaw angles in degrees."""
    d = (a - b + 180.0) % 360.0 - 180.0
    return abs(d)


def _validate_pair(ref: list[dict], cand: list[dict], warmup: int) -> None:
    if not ref or not cand:
        raise ValueError("empty trace")
    if len(ref) != len(cand):
        raise ValueError("trace length mismatch")
    if not isinstance(warmup, int) or not 0 <= warmup < len(ref):
        raise ValueError("warmup must leave at least one comparison tick")
    timed = any("sim_time_s" in row for row in ref + cand)
    for trace in (ref, cand):
        previous = None
        for row in trace:
            for key in ("x", "y", "yaw_deg", "speed_mps") + tuple(
                    k for k in ("z", "throttle", "steer", "brake") if k in row):
                if not math.isfinite(float(row[key])):
                    raise ValueError(f"non-finite telemetry: {key}")
            if timed:
                current = float(row["sim_time_s"])
                if not math.isfinite(current) or (previous is not None and current <= previous):
                    raise ValueError("timestamps must be finite and strictly increasing")
                previous = current
    if timed:
        for r, c in zip(ref, cand):
            if not math.isclose(float(r["sim_time_s"]), float(c["sim_time_s"]),
                                rel_tol=0.0, abs_tol=1e-6):
                raise ValueError("simulation timestamps do not align")


def compare_traces(ref: list[dict], cand: list[dict], tol: dict,
                   warmup: int = 0) -> dict:
    """Compare candidate against reference; return metrics + verdict.

    `warmup` skips the first N ticks (physics settling) before comparing.
    """
    try:
        _validate_pair(ref, cand, warmup)
        for key in ("pos_tol_m", "yaw_tol_deg", "speed_tol_mps", "final_pos_tol_m"):
            if not math.isfinite(float(tol[key])) or float(tol[key]) < 0:
                raise ValueError(f"invalid tolerance: {key}")
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        return {"verdict": "FAIL", "valid": False, "reason": str(exc),
                "n_compared": 0}
    n = len(ref)
    start = warmup

    pos_errs, yaw_errs, speed_errs = [], [], []
    ticks_within = 0

    for i in range(start, n):
        r, c = ref[i], cand[i]
        pe = _euclid(float(r["x"]), float(r["y"]),
                     float(c["x"]), float(c["y"]))
        ye = _angle_diff_deg(float(r["yaw_deg"]), float(c["yaw_deg"]))
        se = abs(float(r["speed_mps"]) - float(c["speed_mps"]))
        pos_errs.append(pe)
        yaw_errs.append(ye)
        speed_errs.append(se)
        if (pe <= tol["pos_tol_m"] and ye <= tol["yaw_tol_deg"]
                and se <= tol["speed_tol_mps"]):
            ticks_within += 1

    m = len(pos_errs)
    final_pos_err = _euclid(
        float(ref[n - 1]["x"]), float(ref[n - 1]["y"]),
        float(cand[n - 1]["x"]), float(cand[n - 1]["y"]),
    )
    metrics = {
        "n_compared": m,
        "warmup_skipped": start,
        "max_pos_err_m": round(max(pos_errs), 4),
        "mean_pos_err_m": round(sum(pos_errs) / m, 4),
        "max_yaw_err_deg": round(max(yaw_errs), 4),
        "max_speed_err_mps": round(max(speed_errs), 4),
        "final_pos_err_m": round(final_pos_err, 4),
        "ticks_within_tol": ticks_within,
        "frac_ticks_within_tol": round(ticks_within / m, 4),
    }
    passed = (
        max(pos_errs) <= tol["pos_tol_m"]
        and max(yaw_errs) <= tol["yaw_tol_deg"]
        and max(speed_errs) <= tol["speed_tol_mps"]
        and final_pos_err <= tol["final_pos_tol_m"]
    )
    return {"verdict": "PASS" if passed else "FAIL",
            "valid": True, "alignment": "simulation_time" if "sim_time_s" in ref[0] else "row_index",
            "tolerances": tol, "metrics": metrics}


def tolerance_sweep(ref: list[dict], cand: list[dict],
                    sweep_m: list[float], warmup: int = 0) -> list[dict]:
    """For each position tolerance, report fraction of ticks within it."""
    _validate_pair(ref, cand, warmup)
    if any(not math.isfinite(float(t)) or float(t) < 0 for t in sweep_m):
        raise ValueError("sweep tolerances must be finite and nonnegative")
    n = len(ref)
    start = warmup
    pos_errs = [
        _euclid(float(ref[i]["x"]), float(ref[i]["y"]),
                float(cand[i]["x"]), float(cand[i]["y"]))
        for i in range(start, n)
    ]
    out = []
    for tol_m in sweep_m:
        within = sum(1 for e in pos_errs if e <= tol_m)
        out.append({"pos_tol_m": tol_m,
                    "frac_within": round(within / len(pos_errs), 4)})
    return out


def verify_files(ref_csv: str, cand_csv: str, tol: dict) -> dict:
    return compare_traces(load_telemetry(ref_csv),
                          load_telemetry(cand_csv), tol)


def write_verification(out_dir: str, report: dict,
                       filename: str = "verification.json") -> str:
    out = os.path.join(out_dir, filename)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    return out
