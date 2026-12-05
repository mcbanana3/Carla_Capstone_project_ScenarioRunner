from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.coverage.lead_brake import CoverageTracker, declared_input_count, input_bin


def test_bin_edges_and_declared_denominator():
    assert [input_bin(value, [6, 8, 10, 12, 14]) for value in (6, 8, 14)] == [0, 1, 3]
    for invalid in (float("nan"), 5, 15):
        with pytest.raises(ValueError):
            input_bin(invalid, [6, 8, 10, 12, 14])
    assert declared_input_count() == 144


def test_coverage_delta_only_credits_complete_evidence(monkeypatch):
    monkeypatch.setattr("src.coverage.lead_brake.input_cells", lambda _: {"cell-a", "cell-b"})
    monkeypatch.setattr("src.coverage.lead_brake.behavior_cell", lambda *_: {"cell": "behavior-a"})
    tracker = CoverageTracker()
    incomplete = tracker.observe({"scenario": {}}, {"evidence_status": "INCONCLUSIVE"})
    assert incomplete["input_after"] == 0
    assert incomplete["pilot_observations"]["input_cells"] == ["cell-a", "cell-b"]
    assert tracker.observe({}, {"evidence_status": "INVALID"})["pilot_observations"] is None
    first = tracker.observe({"scenario": {}}, {"evidence_status": "COMPLETE"})
    repeat = tracker.observe({"scenario": {}}, {"evidence_status": "COMPLETE"})
    assert first["new_input_pairs"] == ["cell-a", "cell-b"]
    assert first["new_behavior_cells"] == ["behavior-a"]
    assert repeat["new_input_pairs"] == []
    assert repeat["input_before"] == repeat["input_after"] == 2
