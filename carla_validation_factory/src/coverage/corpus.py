"""Persistent, hash-bound pilot case records and coverage replay."""

import hashlib
import json
from pathlib import Path

from src.coverage.lead_brake import CoverageTracker, definition_hash
from src.provenance.hashing import sha256_file


def case_key(bundle, report):
    setup = bundle["setup"]
    identity = {
        "scenario_id": bundle["scenario_id"],
        "map_sha256": setup["opendrive_sha256"],
        "route_sha256": report["route_sha256"],
        "seed": bundle["scenario"]["execution_seed"],
        "clock": bundle["fixed_delta_seconds"],
    }
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def build_pilot_corpus(runs, root):
    """Rebuild a catalog from independently checked observations and evidence files."""
    tracker = CoverageTracker()
    cases = {}
    for directory, bundle, observations, report in runs:
        evidence = Path(directory) / "interaction_evidence.json"
        digest = sha256_file(evidence)
        if digest != report["evidence_sha256"]:
            raise ValueError(f"evidence digest changed: {evidence}")
        key = case_key(bundle, report)
        case = cases.setdefault(key, {
            "case_id": key, "scenario_id": bundle["scenario_id"], "parent_case_id": None,
            "source": "hand-authored engineering fixture", "attempts": [],
        })
        run_id = Path(directory).name
        if any(attempt["run_id"] == run_id for attempt in case["attempts"]):
            raise ValueError(f"duplicate run ID: {run_id}")
        delta = tracker.observe(bundle, observations)
        case["attempts"].append({
            "run_id": run_id, "evidence": Path(evidence).resolve().relative_to(root).as_posix(),
            "evidence_sha256": digest, "evidence_status": observations["evidence_status"],
            "coverage_delta": delta,
        })
    return {
        "schema": "carla_validation_factory/lead_brake_pilot_corpus/v1",
        "definition_sha256": definition_hash(),
        "cases": list(cases.values()),
        "accepted_input_pairs": sorted(tracker.input),
        "accepted_behavior_cells": sorted(tracker.behavior),
    }
