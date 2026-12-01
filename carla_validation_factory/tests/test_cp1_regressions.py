"""Regression tests for incomplete evidence and offline evidence replay."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.replay.verifier import compare_traces, tolerance_sweep
from src.oracle.oracle import evaluate
from src.provenance.evidence import save_oracle_inputs, seal_run, verify_sealed_run

TOL = {"pos_tol_m": .5, "yaw_tol_deg": 5., "speed_tol_mps": .5, "final_pos_tol_m": 1.}
CFG = {"oracle": {"offroad_tol_m": 2., "nearmiss_dist_m": 2., "stuck_speed_mps": .1,
                  "stuck_window_ticks": 5, "stuck_after_tick": 2},
       "carla": {"town": "Town01"},
       "sim": {"seed": 42, "fixed_delta_seconds": .05, "duration_seconds": .5},
       "ego": {"throttle": .35, "steer": 0, "brake": 0},
       "recording": {"enabled": True, "filename": "recording.log"}}


def rows(n=10):
    return [{"sim_time_s": (i + 1) * .05, "x": i, "y": 0, "yaw_deg": 0,
             "speed_mps": 1} for i in range(n)]


@pytest.mark.parametrize("candidate", [[], rows(1), rows(11)])
def test_incomplete_or_extra_trace_fails(candidate):
    report = compare_traces(rows(), candidate, TOL)
    assert report["verdict"] == "FAIL" and not report["valid"]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "bad"])
def test_bad_telemetry_before_warmup_cannot_be_hidden(value):
    candidate = rows()
    candidate[0]["x"] = value
    assert not compare_traces(rows(), candidate, TOL, warmup=2)["valid"]


def test_shifted_or_nonmonotonic_timestamps_fail():
    for value in (.15, 0):
        candidate = rows()
        candidate[1]["sim_time_s"] = value
        assert not compare_traces(rows(), candidate, TOL)["valid"]


def test_missing_timestamp_fails():
    candidate = rows()
    del candidate[1]["sim_time_s"]
    assert not compare_traces(rows(), candidate, TOL)["valid"]


def test_rounding_does_not_hide_tolerance_breach():
    candidate = rows()
    candidate[1]["x"] += .50001
    assert compare_traces(rows(), candidate, TOL)["verdict"] == "FAIL"


@pytest.mark.parametrize("warmup", [-1, 10, 100])
def test_invalid_warmup_fails(warmup):
    assert not compare_traces(rows(), rows(), TOL, warmup)["valid"]


def test_sweep_rejects_empty_and_mismatched_traces():
    for candidate in ([], rows(1)):
        with pytest.raises(ValueError):
            tolerance_sweep(rows(), candidate, [.5])


def test_empty_or_nonfinite_oracle_is_invalid():
    assert evaluate([], CFG["oracle"])["verdict"] == "INVALID"
    telemetry = rows()
    telemetry[0]["speed_mps"] = float("nan")
    assert evaluate(telemetry, CFG["oracle"], [], [.1] * 10)["verdict"] == "INVALID"


def test_missing_sensor_evidence_cannot_pass():
    assert evaluate(rows(), CFG["oracle"])["verdict"] == "INCONCLUSIVE"
    assert evaluate(rows(), CFG["oracle"], [], [.1] * 9)["verdict"] == "INVALID"


def test_short_run_marks_stuck_detector_unevaluated():
    report = evaluate(rows(3), CFG["oracle"], [], [.1] * 3)
    assert not report["stuck"]["evaluated"]


def test_saved_inputs_can_be_rejudged_and_tampering_detected(tmp_path):
    import csv
    with (tmp_path / "telemetry.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows()[0]))
        writer.writeheader()
        writer.writerows(rows())
    (tmp_path / "meta.json").write_text("{}")
    (tmp_path / "recording.log").write_bytes(b"test recording fixture, not a CARLA replay")
    save_oracle_inputs(tmp_path, [], [.1] * 10)
    manifest, report = seal_run(tmp_path, CFG, "0.9.16", "0.9.16", tmp_path)
    assert report["verdict"] == "PASS"
    assert "oracle_inputs.json" in manifest["evidence"]
    assert all(verify_sealed_run(tmp_path).values())
    inputs = json.loads((tmp_path / "oracle_inputs.json").read_text())
    inputs["distances_to_road"][3] = 10
    (tmp_path / "oracle_inputs.json").write_text(json.dumps(inputs))
    checks = verify_sealed_run(tmp_path)
    assert not checks["artifact_hashes"]
    assert not checks["oracle_rejudgment"]


def test_baseline_recording_is_required_when_enabled(tmp_path):
    (tmp_path / "telemetry.csv").write_text("x,y,speed_mps\n" + "0,0,1\n" * 10)
    (tmp_path / "meta.json").write_text("{}")
    save_oracle_inputs(tmp_path, [], [.1] * 10)
    with pytest.raises(ValueError, match="missing or empty"):
        seal_run(tmp_path, CFG, "0.9.16", "0.9.16", tmp_path)
