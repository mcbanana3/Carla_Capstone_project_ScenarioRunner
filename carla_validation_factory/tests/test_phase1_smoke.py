"""Offline smoke tests. These DO NOT require CARLA to be running."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.telemetry.collector import TelemetryRow
from src.telemetry.writer import (
    make_run_dir, write_telemetry, write_meta, TELEMETRY_FIELDS,
)


def _fake_rows(n=5):
    rows = []
    for i in range(n):
        rows.append(TelemetryRow(
            frame=i, sim_time_s=i * 0.05, x=float(i), y=0.0, z=0.0,
            yaw_deg=0.0, speed_mps=float(i), throttle=0.5, steer=0.0, brake=0.0,
        ))
    return rows


def test_row_has_all_fields():
    row = _fake_rows(1)[0]
    assert set(row.as_dict().keys()) == set(TELEMETRY_FIELDS)


def test_write_and_read_telemetry(tmp_path):
    run_id, run_path = make_run_dir(str(tmp_path), "run_test")
    csv_path = write_telemetry(run_path, _fake_rows(5))
    meta_path = write_meta(run_path, {"run_id": run_id, "n_ticks": 5})

    assert os.path.exists(csv_path)
    assert os.path.exists(meta_path)

    with open(csv_path, encoding="utf-8") as f:
        lines = f.read().strip().splitlines()
    assert lines[0].split(",") == TELEMETRY_FIELDS
    assert len(lines) == 6