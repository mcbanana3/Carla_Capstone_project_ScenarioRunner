from copy import deepcopy
from pathlib import Path
import sys

import pytest

FACTORY = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FACTORY), str(FACTORY / "scripts")]
from run_cp2_minimization_fixture import fixture_bundle, observe, TARGET
from src.minimization.reducer import digest, minimize, verdict, verify_bundle


def test_fixture_reduces_context_and_reserves_fresh_checks():
    result = fixture_bundle()
    assert verify_bundle(result)
    assert result["status"] == "CONFIRMED_REDUCTION"
    assert result["structural_one_minimal"]
    case = result["retained_case"]
    assert case["required_actors"] == result["source"]["required_actors"]
    assert case["execution_seed"] == result["source"]["execution_seed"]
    assert case["optional_actors"] == []
    assert case["optional_events"] == ["merge_cue"]
    assert case["horizon_ticks"] == 38
    assert case["parameters"] == {"closing_speed_mps": 8.0, "marker_offset_m": 0}
    assert len(result["attempts"][-1]["call_ids"]) == 5
    assert not result["attempts"][-1]["cached"]
    assert any(row["cached"] for row in result["attempts"])


def test_predicate_rejects_different_mechanism_and_unresolved_evidence():
    case = fixture_bundle()["source"]
    case["optional_events"].remove("merge_cue")
    assert verdict(TARGET, observe(case, 1), 100, 8) == "CHANGED"
    assert verdict(TARGET, {"evidence_status": "INCONCLUSIVE"}, 100, 8) == "UNRESOLVED"
    delayed = {"evidence_status": "COMPLETE", "events": [{"tick": 97, "signature": TARGET}]}
    assert verdict(TARGET, delayed, 100, 8) == "CHANGED"


def test_budget_limit_and_flaky_final_evidence():
    fixture = fixture_bundle()
    calls = iter(("COMPLETE", "COMPLETE", "INCONCLUSIVE", "COMPLETE", "COMPLETE"))

    def execute(case, _remaining):
        return {**observe(case, 1), "evidence_status": next(calls)}

    result = minimize(fixture["source"], TARGET, fixture["source_observations"], execute,
                      lambda _: True, domains=fixture["domains"], buffer_ticks=8,
                      minimum_horizon=20, call_budget=5)
    assert verify_bundle(result)
    assert result["budget_limited"]
    assert result["status"] == "UNRESOLVED"
    assert len(result["calls"]) == 5
    assert not result["structural_one_minimal"]


def test_verifier_rejects_forged_confirmation_even_if_resealed():
    result = deepcopy(fixture_bundle())
    result["calls"][-1]["observation"]["events"].clear()
    result["bundle_sha256"] = digest({k: v for k, v in result.items() if k != "bundle_sha256"})
    with pytest.raises(ValueError, match="call case or outcome"):
        verify_bundle(result)
