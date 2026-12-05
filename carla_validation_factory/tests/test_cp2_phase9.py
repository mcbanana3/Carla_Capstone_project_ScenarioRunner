from dataclasses import replace
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.execution.lifecycle import RunStatus, Termination
from src.oracle.encounters import collision_episodes
from src.oracle.geometry import following_ttc_s, surface_gap_m
from src.oracle.multi_actor import assess_interactions
from src.telemetry.multi_actor import ActorBinding, ActorRegistry


def box(x=0, z=0, angle=0):
    return [[x + a * math.cos(angle) - b * math.sin(angle),
             a * math.sin(angle) + b * math.cos(angle), z + c]
            for a in (-2, 2) for b in (-1, 1) for c in (0, 1)]


def test_surface_gap_handles_rotation_and_overpass():
    assert surface_gap_m(box(), box(x=5, angle=math.pi / 2)) == pytest.approx(2)
    assert surface_gap_m(box(), box(x=1, angle=math.pi / 2)) == 0
    assert surface_gap_m(box(), box(z=3)) is None
    assert following_ttc_s(6, 2) == 3
    assert following_ttc_s(6, 0) is None


def test_episode_grouping_counts_contacts_separately():
    callbacks = [
        {"actor": actor, "other_actor": other, "world_frame": frame, "impulse": impulse}
        for actor, other, frame, impulse in [
            ("ego", "lead_0", 10, 25), ("lead_0", "ego", 20, 30),
            ("ego", "barrier_0", 21, 3), ("ego", "lead_0", 31, 1),
        ]
    ]
    grouped = collision_episodes(callbacks, fixed_delta_seconds=0.05)
    assert [item["callback_count"] for item in grouped] == [2, 1, 1]
    assert grouped[0]["peak_impulse"] == 30


def test_registry_explicitly_records_missing_required_role():
    ego, lead = (SimpleNamespace(id=index, type_id="vehicle.test") for index in (4, 9))
    registry = ActorRegistry([ActorBinding("lead_0", lead), ActorBinding("ego", ego)])
    snapshot = SimpleNamespace(frame=80, timestamp=SimpleNamespace(elapsed_seconds=4.0),
                               find=lambda _: None)
    frame = registry.capture(snapshot, 0)
    assert frame["missing_required_roles"] == ["ego", "lead_0"]
    assert frame["actors"]["lead_0"]["present"] is False


def test_offline_interaction_assessment_distinguishes_sensor_uncertainty():
    actors = {
        "ego": {"required": True, "present": True, "box_vertices_m": box()},
        "lead_0": {"required": True, "present": True, "box_vertices_m": box(x=5)},
    }
    frames = [{"relative_tick": tick, "world_frame": 80 + tick,
               "actors": actors, "missing_required_roles": []} for tick in range(2)]
    end = Termination(RunStatus.COMPLETED_HORIZON, 1, 1, "horizon", "SUCCESS", True)
    report = assess_interactions(frames, [], end, fixed_delta_seconds=0.05)
    assert report["evidence_status"] == "COMPLETE"
    assert report["minimum_pair_gaps"][0]["minimum_gap_m"] == 1
    uncertain = replace(end, sensors_complete=False)
    assert assess_interactions(frames, [], uncertain, fixed_delta_seconds=0.05)["evidence_status"] == "INCONCLUSIVE"
    frames[-1]["missing_required_roles"] = ["lead_0"]
    assert assess_interactions(frames, [], end, fixed_delta_seconds=0.05)["evidence_status"] == "INVALID"
