"""Pilot lead-braking coverage and deterministic per-case deltas."""

from bisect import bisect_right
import hashlib
from itertools import combinations
import json
import math

from src.scenarios.spec import validate_lead_brake


DEFINITION = {
    "version": "lead-brake-pilot-v1",
    "domain": "pilot-v1",
    "map": "Town01",
    "input_edges": {
        "ego_speed_mps": [6, 8, 10, 12, 14],
        "lead_speed_mps": [4, 6, 8, 10, 12],
        "gap_m": [8, 16, 24, 32, 40],
        "trigger_s": [2, 3, 4, 5, 6],
        "brake": [0.3, 0.5, 0.7, 1.0],
    },
    "behavior_thresholds": {"minimum_gap_m": [1, 3, 5], "peak_closing_mps": [1, 3, 6]},
    "behavior_response": "any positive ego brake after the declared trigger",
    "denominator": "declared pairwise combinations before geometric feasibility filtering",
}


def definition_hash():
    return hashlib.sha256(json.dumps(DEFINITION, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def input_bin(value, edges):
    if not math.isfinite(value) or not edges[0] <= value <= edges[-1]:
        raise ValueError("input is outside the coverage definition")
    return min(bisect_right(edges, value) - 1, len(edges) - 2)


def input_cells(payload):
    spec = validate_lead_brake(payload)
    if spec["domain_version"] != DEFINITION["domain"] or spec["map"] != DEFINITION["map"]:
        raise ValueError("scenario is outside the coverage map or domain")
    lead, event = spec["actors"][0], spec["events"][0]
    values = {
        "ego_speed_mps": spec["ego"]["target_speed_mps"],
        "lead_speed_mps": lead["target_speed_mps"],
        "gap_m": lead["initial_bumper_gap_m"],
        "trigger_s": event["trigger_tick"] * spec["simulation"]["fixed_delta_seconds"],
        "brake": event["brake"],
    }
    bins = [(name, input_bin(value, DEFINITION["input_edges"][name])) for name, value in sorted(values.items())]
    return {f"{left}={a}|{right}={b}" for (left, a), (right, b) in combinations(bins, 2)}


def declared_input_count():
    return sum((len(a) - 1) * (len(b) - 1)
               for a, b in combinations(DEFINITION["input_edges"].values(), 2))


def forward_closing_mps(ego, lead, forward_xy):
    return sum((ego["velocity_mps"][i] - lead["velocity_mps"][i]) * forward_xy[i]
               for i in range(2))


def behavior_cell(bundle, observations):
    minimum = next(item["minimum_gap_m"] for item in observations["minimum_pair_gaps"]
                   if item["actor_pair"] == ["ego", "lead_0"])
    trigger = bundle["trigger"]["trigger_tick"]
    first = bundle["frames"][0]["actors"]
    yaw = math.radians(first["ego"]["rotation_deg"]["yaw"])
    forward = (math.cos(yaw), math.sin(yaw))
    post_trigger = [frame["actors"] for frame in bundle["frames"] if frame["relative_tick"] > trigger]
    closing = max((forward_closing_mps(actors["ego"], actors["lead_0"], forward)
                   for actors in post_trigger), default=0.0)
    closing = max(0.0, closing)
    braked = any(actors["ego"]["applied_control"]["brake"] > 0 for actors in post_trigger)
    thresholds = DEFINITION["behavior_thresholds"]
    return {
        "cell": f"gap={bisect_right(thresholds['minimum_gap_m'], minimum)}|"
                f"closing={bisect_right(thresholds['peak_closing_mps'], closing)}|ego_braked={int(braked)}",
        "minimum_gap_m": minimum, "peak_post_trigger_closing_mps": closing,
        "ego_braked_after_trigger": braked,
    }


class CoverageTracker:
    def __init__(self):
        self.input = set()
        self.behavior = set()

    def observe(self, bundle, observations):
        prior_input, prior_behavior = len(self.input), len(self.behavior)
        accepted = observations["evidence_status"] == "COMPLETE"
        # Preserve pilot observations while excluding uncertain runs from coverage credit.
        preview = None
        if observations["evidence_status"] in ("COMPLETE", "INCONCLUSIVE"):
            preview = {"input_cells": sorted(input_cells(bundle["scenario"])),
                       "behavior": behavior_cell(bundle, observations)}
        if accepted:
            new_input = sorted(set(preview["input_cells"]) - self.input)
            new_behavior = sorted({preview["behavior"]["cell"]} - self.behavior)
            self.input.update(preview["input_cells"])
            self.behavior.add(preview["behavior"]["cell"])
        else:
            new_input, new_behavior = [], []
        return {
            "definition_sha256": definition_hash(), "accepted": accepted, "pilot_observations": preview,
            "input_before": prior_input, "input_after": len(self.input),
            "behavior_before": prior_behavior, "behavior_after": len(self.behavior),
            "new_input_pairs": new_input, "new_behavior_cells": new_behavior,
        }
