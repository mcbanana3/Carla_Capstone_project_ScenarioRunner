"""Recompute Phase 9 interaction observations from a saved JSON evidence bundle."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.execution.lifecycle import RunStatus, Termination
from src.oracle.multi_actor import assess_interactions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    with args.bundle.open(encoding="utf-8") as source:
        evidence = json.load(source)
    if evidence["schema"] != "carla_validation_factory/interaction_evidence/v2":
        parser.error("expected CP2 interaction evidence v2")
    terminal = dict(evidence["termination"])
    terminal["status"] = RunStatus(terminal["status"])
    report = assess_interactions(
        evidence["frames"], evidence["collision_callbacks"], Termination(**terminal),
        fixed_delta_seconds=evidence["fixed_delta_seconds"],
        allow_early_stop=evidence.get("allow_early_stop", False),
        terminal_condition_verified=evidence.get("terminal_condition_verified", False),
    )
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["evidence_status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
