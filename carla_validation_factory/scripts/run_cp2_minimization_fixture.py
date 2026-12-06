"""Exercise and verify the Phase 13 reducer on a deterministic offline fixture."""

import argparse
import json
import math
from pathlib import Path

from run_cp2_phase7 import FACTORY
from run_cp2_phase8_nominal import write_json
from src.minimization.reducer import minimize, verify_bundle
from src.telemetry.writer import make_run_dir


TARGET = {"family": "lead_brake", "category": "collision",
          "roles": ["ego", "lead_0"], "mechanism": "same-lane rear contact"}
UNRELATED = {"family": "lead_brake", "category": "collision",
             "roles": ["ego", "guardrail"], "mechanism": "roadside contact"}


def observe(case, remaining_seconds):
    """Analytic fixture evaluator. The merge cue is required, other context is removable."""
    contact_tick = math.ceil(12 / (case["parameters"]["closing_speed_mps"] * 0.05))
    signature = TARGET if "merge_cue" in case["optional_events"] else UNRELATED
    events = [{"signature": signature, "tick": contact_tick}] if contact_tick <= case["horizon_ticks"] else []
    return {"evidence_status": "COMPLETE", "events": events, "fixture": "analytic"}


def fixture_bundle():
    source = {"family": "lead_brake", "execution_seed": 42, "required_actors": ["ego", "lead_0"],
              "optional_actors": ["parked_1", "parked_2"],
              "optional_events": ["lighting_cue", "merge_cue", "marker_cue"],
              "horizon_ticks": 100, "parameters": {"closing_speed_mps": 8.0, "marker_offset_m": 3.0}}

    def validate(case):
        return (case["required_actors"] == source["required_actors"]
                and case["execution_seed"] == source["execution_seed"]
                and 4 <= case["parameters"]["closing_speed_mps"] <= 10
                and 0 <= case["parameters"]["marker_offset_m"] <= 5)

    return minimize(source, TARGET, [observe(source, 1.0) for _ in range(5)], observe,
                    validate, domains={"closing_speed_mps": (4, 10, 6),
                                       "marker_offset_m": (0, 5, 0)},
                    buffer_ticks=8, minimum_horizon=20)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="Verify an existing minimization bundle.")
    args = parser.parse_args()
    if args.verify:
        verify_bundle(json.loads(args.verify.read_text(encoding="utf-8")))
        print(f"Verified {args.verify}")
        return
    bundle = fixture_bundle()
    verify_bundle(bundle)
    _, folder = make_run_dir(str(FACTORY / "results/cp2/phase13"))
    path = Path(folder) / "fixture_minimization.json"
    write_json(path, bundle)
    verify_bundle(json.loads(path.read_text(encoding="utf-8")))
    print(f"{bundle['status']}: {len(bundle['calls'])} offline calls")
    print(f"Bundle: {path}")


if __name__ == "__main__":
    main()
