"""Compare role-aligned CP2 runs independently of simulator actor IDs."""

import math

from src.execution.lifecycle import RunStatus, Termination
from src.oracle.multi_actor import assess_interactions
from src.replay.verifier import compare_traces


TOLERANCES = {"pos_tol_m": 0.5, "yaw_tol_deg": 5.0,
              "speed_tol_mps": 0.5, "final_pos_tol_m": 1.0}
EVENT_TOLERANCE_TICKS = 2
ROLES = {"lead_brake": ("ego", "lead_0"), "crossing_traffic": ("ego", "crossing_0")}


def _trace(bundle, roles):
    dt = bundle["fixed_delta_seconds"]
    if not math.isfinite(dt) or dt <= 0:
        raise ValueError("invalid fixed timestep")
    trace = {role: [] for role in roles}
    frames = bundle["frames"]
    if not frames:
        raise ValueError("empty measurement trace")
    start = frames[0]["world_frame"]
    start_time = frames[0]["world_time_s"]
    for tick, row in enumerate(frames):
        timestamp = row["world_time_s"] - start_time
        if (row["relative_tick"] != tick or row["world_frame"] != start + tick
                or not math.isclose(timestamp, tick * dt, rel_tol=0, abs_tol=1e-5)):
            raise ValueError("measurement ticks, world frames or timestamps are discontinuous")
        actors = row["actors"]
        if row["missing_required_roles"] or {role for role, actor in actors.items()
                                              if actor["required"]} != set(roles):
            raise ValueError("required actor roles differ from the fixture contract")
        for role in roles:
            actor = actors[role]
            if not actor["present"]:
                raise ValueError(f"required role is absent: {role}")
            x, y, z = actor["position_m"]
            vx, vy, vz = actor["velocity_mps"]
            trace[role].append({"x": x, "y": y, "z": z, "yaw_deg": actor["rotation_deg"]["yaw"],
                                "speed_mps": math.hypot(vx, vy, vz), "sim_time_s": tick * dt})
    return trace


def _terminal(bundle):
    end = Termination(**bundle["termination"])
    return (end.status == RunStatus.COMPLETED_HORIZON
            and end.scenario_status == "SUCCESS"
            and end.terminal_tick == end.planned_ticks == len(bundle["frames"]) - 1
            and not bundle.get("cleanup_errors"))


def _episode_key(episode):
    return tuple(sorted("external" if role.startswith("external:") else role
                        for role in episode["actor_pair"]))


def _observations(bundle):
    return assess_interactions(bundle["frames"], bundle["collision_callbacks"],
                               Termination(**bundle["termination"]),
                               fixed_delta_seconds=bundle["fixed_delta_seconds"])


def compare_runs(reference, candidate, family, *, reference_events=None, candidate_events=None):
    """Report strict trace, fixture-event and collision-mechanism agreement."""
    try:
        if reference["fixed_delta_seconds"] != candidate["fixed_delta_seconds"]:
            raise ValueError("fixed timesteps differ")
        baseline, rerun = (_trace(bundle, ROLES[family]) for bundle in (reference, candidate))
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        return {"strict_trace": "INVALID", "fixture_events": "UNRESOLVED",
                "collision_mechanism": "UNRESOLVED", "reason": str(error)}

    overlap = min(len(reference["frames"]), len(candidate["frames"]))
    roles = {role: compare_traces(baseline[role][:overlap], rerun[role][:overlap], TOLERANCES)
             for role in ROLES[family]}
    same_length = len(reference["frames"]) == len(candidate["frames"])
    terminals_valid = _terminal(reference) and _terminal(candidate)
    if any(not row["valid"] for row in roles.values()):
        strict = "INVALID"
    elif not same_length or not terminals_valid:
        strict = "FAIL"
    else:
        strict = "PASS" if all(row["verdict"] == "PASS" for row in roles.values()) else "FAIL"

    event_pairs = {}
    for name in sorted(set(reference_events or {}) | set(candidate_events or {})):
        left = (reference_events or {}).get(name)
        right = (candidate_events or {}).get(name)
        delta = right - left if left is not None and right is not None else None
        event_pairs[name] = {"reference_tick": left, "candidate_tick": right, "delta_ticks": delta,
                             "verdict": ("UNRESOLVED" if left is None and right is None else
                                         "PASS" if delta is not None and abs(delta) <= EVENT_TOLERANCE_TICKS
                                         else "FAIL")}
    fixture = "UNRESOLVED"
    if terminals_valid and event_pairs:
        verdicts = {event["verdict"] for event in event_pairs.values()}
        fixture = "FAIL" if "FAIL" in verdicts else "PASS" if verdicts == {"PASS"} else "UNRESOLVED"

    judgments = [_observations(bundle) for bundle in (reference, candidate)]
    episodes = [sorted((_episode_key(row), row["first_world_frame"] - bundle["frames"][0]["world_frame"],
                        row["last_world_frame"] - bundle["frames"][0]["world_frame"])
                       for row in observation.get("collision_episodes", []))
                for bundle, observation in zip((reference, candidate), judgments)]
    mechanism = collision_timing = "UNRESOLVED"
    if terminals_valid and all(row["evidence_status"] == "COMPLETE" for row in judgments):
        left, right = episodes
        mechanism = "PASS" if [row[0] for row in left] == [row[0] for row in right] else "FAIL"
        collision_timing = "PASS" if mechanism == "PASS" and all(
            abs(a[1] - b[1]) <= EVENT_TOLERANCE_TICKS and abs(a[2] - b[2]) <= EVENT_TOLERANCE_TICKS
            for a, b in zip(left, right)) else "FAIL"
    return {"strict_trace": strict, "overlap_only": not same_length,
            "reference_snapshots": len(reference["frames"]), "candidate_snapshots": len(candidate["frames"]),
            "terminal_ticks": [bundle["termination"]["terminal_tick"] for bundle in (reference, candidate)],
            "roles": roles, "fixture_events": fixture, "event_details": event_pairs,
            "event_tolerance_ticks": EVENT_TOLERANCE_TICKS, "collision_mechanism": mechanism,
            "collision_timing": collision_timing, "observed_collision_episodes": episodes,
            "evidence_status": [row["evidence_status"] for row in judgments]}
