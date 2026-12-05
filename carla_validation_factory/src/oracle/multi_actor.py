"""Offline evidence checks and pairwise observations for CP2 fixtures."""

from itertools import combinations

from src.oracle.encounters import collision_episodes
from src.oracle.geometry import surface_gap_m


def assess_interactions(frames, callbacks, termination, *, fixed_delta_seconds,
                        allow_early_stop=False, terminal_condition_verified=False):
    """Report measured observations with an independent evidence status."""
    terms = list(frames)
    frame_numbers = [row["world_frame"] for row in terms]
    if (not terms or any(b != a + 1 for a, b in zip(frame_numbers, frame_numbers[1:]))):
        return {"evidence_status": "INVALID", "reason": "missing or nonconsecutive world frames"}

    required = {role for role, state in terms[0]["actors"].items() if state["required"]}
    if "ego" not in required or any(
        row["missing_required_roles"]
        or required != {role for role, state in row["actors"].items() if state["required"]}
        or any(not row["actors"][role]["present"] for role in required)
        for row in terms
    ):
        return {"evidence_status": "INVALID", "reason": "required actor evidence is missing or inconsistent"}

    try:
        frame_set = set(frame_numbers)
        callbacks = list(callbacks)
        if any(event["world_frame"] not in frame_set for event in callbacks):
            raise ValueError("collision callback outside the measured frames")
        episodes = collision_episodes(callbacks, fixed_delta_seconds=fixed_delta_seconds)
        pairs = {}
        for row in terms:
            present = sorted(role for role, state in row["actors"].items() if state["present"])
            for first, second in combinations(present, 2):
                actors = row["actors"]
                gap = surface_gap_m(actors[first]["box_vertices_m"], actors[second]["box_vertices_m"])
                if gap is None:
                    continue
                pair = (first, second)
                if pair not in pairs or gap < pairs[pair]["minimum_gap_m"]:
                    pairs[pair] = {"actor_pair": list(pair), "minimum_gap_m": gap,
                                   "world_frame": row["world_frame"]}
    except (KeyError, TypeError, ValueError) as exc:
        return {"evidence_status": "INVALID", "reason": str(exc)}

    complete = termination.evidence_complete(
        (row["relative_tick"] for row in terms),
        allow_early_stop=allow_early_stop,
        terminal_condition_verified=terminal_condition_verified,
    )
    return {
        "evidence_status": "COMPLETE" if complete else "INCONCLUSIVE",
        "collision_episodes": episodes,
        "minimum_pair_gaps": list(pairs.values()),
    }
