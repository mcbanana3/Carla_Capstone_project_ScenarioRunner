"""Writes telemetry rows and run metadata to disk under data/<run_id>/."""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone


TELEMETRY_FIELDS = [
    "frame", "sim_time_s", "x", "y", "z", "yaw_deg",
    "speed_mps", "throttle", "steer", "brake",
]


def make_run_dir(data_dir: str, run_id: str | None = None) -> tuple[str, str]:
    """Create data/<run_id>/ and return (run_id, path)."""
    if run_id is None:
        run_id = datetime.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S_%f")
    path = os.path.join(data_dir, run_id)
    os.makedirs(path, exist_ok=False)
    return run_id, path


def write_telemetry(run_path: str, rows: list) -> str:
    """Write telemetry rows to telemetry.csv. Returns the file path."""
    csv_path = os.path.join(run_path, "telemetry.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=TELEMETRY_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row.as_dict())
    return csv_path


def write_meta(run_path: str, meta: dict) -> str:
    """Write run metadata to meta.json. Returns the file path."""
    meta_path = os.path.join(run_path, "meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return meta_path
