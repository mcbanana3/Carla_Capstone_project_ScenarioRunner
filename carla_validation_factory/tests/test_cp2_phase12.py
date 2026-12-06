from copy import deepcopy
from pathlib import Path
import sys

import pytest

FACTORY = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FACTORY), str(FACTORY / "scripts")]
from confirm_cp2_case import events, load_run
from src.replay.confirmation import compare_runs


@pytest.fixture(params=(1, 2), ids=("lead-braking", "crossing"))
def saved_case(request):
    root = FACTORY / "results/cp2/phase11/engineering_seed42_snapshot"
    family, bundle, _, _ = load_run(root / f"call_{request.param:04d}/run")
    return family, bundle


def test_role_alignment_and_event_agreement(saved_case):
    family, reference = saved_case
    candidate = deepcopy(reference)
    for frame in candidate["frames"]:
        frame["world_frame"] += 10000
        for actor in frame["actors"].values():
            actor["actor_id"] += 100
    result = compare_runs(reference, candidate, family, reference_events=events(family, reference),
                          candidate_events=events(family, candidate))
    assert result["strict_trace"] == result["fixture_events"] == "PASS"
    assert result["collision_mechanism"] == "UNRESOLVED"


def test_divergent_adversary_and_truncated_run_fail_strict_comparison(saved_case):
    family, reference = saved_case
    candidate = deepcopy(reference)
    adversary = "lead_0" if family == "lead_brake" else "crossing_0"
    candidate["frames"][50]["actors"][adversary]["position_m"][0] += 0.6
    result = compare_runs(reference, candidate, family)
    assert result["strict_trace"] == "FAIL"
    assert result["roles"]["ego"]["verdict"] == "PASS"
    assert result["roles"][adversary]["verdict"] == "FAIL"

    candidate = deepcopy(reference)
    candidate["frames"].pop()
    result = compare_runs(reference, candidate, family)
    assert result["overlap_only"]
    assert result["strict_trace"] == "FAIL"
    assert all(role["verdict"] == "PASS" for role in result["roles"].values())
