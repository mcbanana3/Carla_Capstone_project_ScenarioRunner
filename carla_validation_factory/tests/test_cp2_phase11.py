from collections import Counter
import json
from pathlib import Path
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.execution.lifecycle import RunStatus
from src.coverage.campaign import extract
from src.experiments.campaign import AttemptResult, CampaignLedger, CampaignSpec
from src.generation.search import FAMILIES, Parent, propose


def test_paired_schedule_and_seed_streams():
    options = {"crossing_candidates": [4, 1, 4]}
    random = [propose(42, i, "random", **options) for i in range(30)]
    guided = [propose(42, i, "guided", **options) for i in range(30)]
    assert Counter(p.family for p in random) == dict.fromkeys(FAMILIES, 15)
    for baseline, treatment in zip(random, guided):
        assert baseline.execution_seed == treatment.execution_seed
        if baseline.ordinal < 10:
            assert baseline.parameters == treatment.parameters
            assert baseline.generation_seed == treatment.generation_seed
        else:
            assert baseline.generation_seed != treatment.generation_seed
            assert treatment.operator == "uniform"
        assert baseline.validation_error is None
        assert baseline == propose(42, baseline.ordinal, "random", crossing_candidates=[1, 4])


def test_guided_records_parent_and_keeps_invalid_slots():
    parent = Parent("lead-parent", "lead_brake", {
        "ego_speed_mps": 6.0, "lead_speed_mps": 4.0, "gap_m": 8.0,
        "trigger_tick": 40, "brake": 0.3,
    }, frozenset({"input"}), frozenset({"behavior"}))
    proposals = [propose(42, i, "guided", crossing_candidates=[1], parents=[parent])
                 for i in range(10, 70, 2)]
    mutations = [proposal for proposal in proposals if proposal.operator == "mutate"]
    assert any(proposal.validation_error for proposal in mutations)
    assert any(proposal.operator == "uniform" for proposal in proposals)
    for proposal in mutations:
        assert proposal.parent_case_id == parent.case_id
        assert 1 <= len(proposal.mutated_fields) <= 2
        assert all(proposal.parameters[name] == value for name, value in parent.parameters.items()
                   if name not in proposal.mutated_fields)


def test_campaign_charges_rejections_and_retries(tmp_path):
    spec = CampaignSpec(42, "random", (1,), 10, 1, 30, 100, "synthetic-v1")

    def identify(proposal):
        if proposal.ordinal == 1:
            raise ValueError("geometry rejected")
        return str(0 if proposal.ordinal == 2 else proposal.ordinal)

    def execute(proposal, call):
        if call["ordinal"] == 0 and call["retry_of"] is None:
            raise TimeoutError("synthetic deadline")
        return AttemptResult(RunStatus.COMPLETED_HORIZON, "completed", ticks=360,
                             storage_bytes=20, evidence_complete=True, artifact_path="synthetic.json",
                             evidence_sha256="a" * 64, input_cells=("test-cell",))

    path = tmp_path / "campaign.sqlite"
    with CampaignLedger(path, spec) as campaign:
        summary = campaign.run(identify, execute)
        assert summary["finished_slots"] == 10
        assert summary["simulator_calls"] == 9
        assert summary["retry_calls"] == 1
        assert summary["known_ticks"] == 8 * 360
        assert summary["known_storage_bytes"] == 8 * 20
        assert summary["statuses"]["INVALID_SPEC"] == summary["statuses"]["DUPLICATE"] == 1
        calls = [row for kind, row in campaign.events() if kind == "call"]
        assert calls[1]["retry_of"] == calls[0]["call_id"]
        results = [row for kind, row in campaign.events() if kind == "result"]
        assert sum(bool(row["new_input_cells"]) for row in results) == 2
    with CampaignLedger(path, spec) as campaign:
        assert campaign.run(identify, execute) == summary
    with pytest.raises(ValueError, match="specification differs"):
        CampaignLedger(path, replace(spec, master_seed=43))


def test_interrupted_campaign_replays_adaptive_decisions(tmp_path):
    spec = CampaignSpec(42, "guided", (1,), 20, 2, 30, 100, "synthetic-v1")

    def identify(proposal):
        return str(proposal.ordinal)

    def execute(proposal, call):
        return AttemptResult(RunStatus.COMPLETED_HORIZON, "completed", evidence_complete=True,
                             artifact_path="synthetic.json", evidence_sha256="a" * 64,
                             behavior_cells=("behavior",))

    def interrupt(proposal, call):
        if call["ordinal"] == 6:
            raise KeyboardInterrupt
        return execute(proposal, call)

    with CampaignLedger(tmp_path / "baseline.sqlite", spec) as baseline:
        baseline.run(identify, execute)
        expected = [row for kind, row in baseline.events() if kind == "proposal"]
    path = tmp_path / "resume.sqlite"
    with CampaignLedger(path, spec) as campaign:
        with pytest.raises(KeyboardInterrupt):
            campaign.run(identify, interrupt)
    with CampaignLedger(path, spec) as campaign:
        with pytest.raises(RuntimeError, match="open call"):
            campaign.run(identify, execute)
        summary = campaign.run(identify, execute, recover_interrupted=True)
        assert summary["statuses"]["INTERRUPTED"] == 1
        assert summary["retry_calls"] == 1
        assert [row for kind, row in campaign.events() if kind == "proposal"] == expected


def test_campaign_limits_call_deadline_and_stops_at_wall_budget(tmp_path, monkeypatch):
    spec = CampaignSpec(42, "random", (1,), 10, 1, 30, 5, "synthetic-v1")
    times = iter((10.0, 15.0))
    monkeypatch.setattr("src.experiments.campaign.time.monotonic", lambda: next(times))

    def execute(proposal, call):
        assert call["timeout_s"] == 5
        raise TimeoutError

    with CampaignLedger(tmp_path / "wall.sqlite", spec) as campaign:
        summary = campaign.run(lambda proposal: str(proposal.ordinal), execute)
        assert summary["stop_reason"] == "wall_budget"
        assert summary["proposed_slots"] == summary["finished_slots"] == 1
        assert summary["simulator_calls"] == 1
        assert summary["retry_calls"] == 0


def test_crossing_coverage_requires_complete_evidence():
    phase10 = Path(__file__).resolve().parents[1] / "results/cp2/phase10"
    tight = phase10 / "run_20261205_192642_432844"
    evidence_path = tight / "crossing_evidence.json"
    if not evidence_path.exists():
        pytest.skip("live Phase 10 evidence bundle is unavailable")
    bundle = json.loads(evidence_path.read_text(encoding="utf-8"))
    report = json.loads((tight / "crossing_report.json").read_text(encoding="utf-8"))
    candidates = [bundle["candidate_index"]]
    arguments = bundle, report["conflict_occupancy"], "crossing_traffic"
    assert extract(*arguments, candidates=candidates) == ("INCONCLUSIVE", (), (), None)

    # Change only the test copy to exercise the positive coverage path.
    bundle["termination"]["sensors_complete"] = True
    status, inputs, behaviors, signature = extract(*arguments, candidates=candidates)
    assert status == "COMPLETE"
    assert inputs == (f"candidate={candidates[0]}|variant=tight",)
    assert behaviors == ("gap=1|arrival_offset=1|overlap=0",)
    assert signature is None
