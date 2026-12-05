"""Versioned coverage extraction from saved Phase 11 engineering evidence."""

from bisect import bisect_right
from hashlib import sha256
import json

from src.coverage.lead_brake import behavior_cell, definition_hash, input_cells
from src.execution.lifecycle import Termination
from src.oracle.multi_actor import assess_interactions


CROSSING_GAP_EDGES_M = (1, 3, 5)
CROSSING_OFFSET_EDGES_S = (0.5, 2, 4)


def coverage_policy(candidates):
    return {
        "version": "cp2-engineering-coverage-v1",
        "lead_brake_definition_sha256": definition_hash(),
        "crossing_inputs": {"candidate_indices": sorted(set(candidates)),
                            "variants": ["nominal", "tight"]},
        "crossing_behavior": {"gap_edges_m": CROSSING_GAP_EDGES_M,
                              "absolute_arrival_offset_edges_s": CROSSING_OFFSET_EDGES_S,
                              "include_simultaneous_occupancy": True},
        "signature": "family and sorted semantic collision roles; external actors grouped",
    }


def extract(bundle, occupancy, family, *, candidates):
    """Rejudge saved measurements before granting any coverage or discovery credit."""
    observations = assess_interactions(
        bundle["frames"], bundle["collision_callbacks"], Termination(**bundle["termination"]),
        fixed_delta_seconds=bundle["fixed_delta_seconds"],
    )
    if observations["evidence_status"] != "COMPLETE":
        return observations["evidence_status"], (), (), None

    if family == "lead_brake":
        inputs = tuple(sorted(input_cells(bundle["scenario"])))
        behaviors = (behavior_cell(bundle, observations)["cell"],)
    elif family == "crossing_traffic":
        candidate, variant = bundle["candidate_index"], bundle["variant"]
        if candidate not in candidates or variant not in ("nominal", "tight"):
            raise ValueError("crossing evidence is outside the configured coverage domain")
        inputs = (f"candidate={candidate}|variant={variant}",)
        pair = next(row for row in observations["minimum_pair_gaps"]
                    if row["actor_pair"] == ["crossing_0", "ego"])
        gap = bisect_right(CROSSING_GAP_EDGES_M, pair["minimum_gap_m"])
        ego, crossing = (occupancy[role] for role in ("ego", "crossing_0"))
        arrivals = ego["first_occupancy_s"], crossing["first_occupancy_s"]
        offset = ("missing" if None in arrivals
                  else bisect_right(CROSSING_OFFSET_EDGES_S, abs(arrivals[1] - arrivals[0])))
        overlap = bool(set(ego["occupied_ticks"]) & set(crossing["occupied_ticks"]))
        behaviors = (f"gap={gap}|arrival_offset={offset}|overlap={int(overlap)}",)
    else:
        raise ValueError(f"unknown campaign family: {family}")

    signatures = sorted({
        tuple(sorted("external" if role.startswith("external:") else role
                     for role in episode["actor_pair"]))
        for episode in observations["collision_episodes"]
    })
    signature = None
    if signatures:
        signature = sha256(json.dumps([family, signatures], separators=(",", ":")).encode()).hexdigest()
    return "COMPLETE", inputs, behaviors, signature
