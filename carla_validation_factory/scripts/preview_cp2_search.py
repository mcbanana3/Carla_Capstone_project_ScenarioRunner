"""Print Phase 11 engineering proposals as JSONL without starting CARLA."""

import argparse
import json

from run_cp2_lead_brake import fixture_spec
from src.generation.search import propose, resolve_lead_brake


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master-seed", type=int, required=True)
    parser.add_argument("--slots", type=int, default=30)
    parser.add_argument("--method", choices=("random", "guided"), default="random",
                        help="Guided preview uses uniform exploration with an empty corpus.")
    parser.add_argument("--crossing-candidate", type=int, action="append", required=True,
                        help="Pre-screened survey index. Repeat for additional candidates.")
    args = parser.parse_args()
    if args.slots < 1 or any(index < 0 for index in args.crossing_candidate):
        parser.error("provide a positive slot count and nonnegative candidate indices")

    template = fixture_spec("nominal")
    # Allow post-trigger sampling even when the trigger selects the 6 s endpoint.
    template["simulation"]["horizon_ticks"] = 360
    for ordinal in range(args.slots):
        proposal = propose(args.master_seed, ordinal, args.method,
                           crossing_candidates=args.crossing_candidate)
        record = proposal.record()
        if proposal.family == "lead_brake":
            record["scenario"] = resolve_lead_brake(proposal, template)
        print(json.dumps(record, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
