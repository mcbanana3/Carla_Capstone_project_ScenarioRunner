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


def test_registry_reuses_vehicle_box_across_snapshots():
    def vector(x=0, y=0, z=0):
        return SimpleNamespace(x=x, y=y, z=z)

    class Vehicle:
        id = 1
        type_id = "vehicle.test"
        box_reads = 0

        @property
        def bounding_box(self):
            self.box_reads += 1
            return SimpleNamespace(get_world_vertices=lambda pose: [pose.location] * 8)

    ego = Vehicle()
    registry = ActorRegistry([ActorBinding("ego", ego)])
    for tick in range(2):
        pose = SimpleNamespace(location=vector(tick), rotation=SimpleNamespace(pitch=0, yaw=0, roll=0))
        sample = SimpleNamespace(get_transform=lambda: pose, get_velocity=vector, get_acceleration=vector)
        snapshot = SimpleNamespace(frame=100 + tick, timestamp=SimpleNamespace(elapsed_seconds=0.05 * tick),
                                   find=lambda _: sample)
        row = registry.capture(snapshot, tick)
        assert row["actors"]["ego"]["box_vertices_m"][0] == [tick, 0, 0]
    assert ego.box_reads == 1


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


@pytest.mark.parametrize("record_video", [False, True])
def test_lead_fixture_ticks_real_behavior_tree(monkeypatch, record_video):
    carla = pytest.importorskip("carla")
    py_trees = pytest.importorskip("py_trees")

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import run_cp2_lead_brake as runner
    import src.oracle.collision_sensor as sensor_module

    class Manager:
        def __init__(self, **kwargs):
            pass

        def load_scenario(self, scenario):
            self.tree = scenario.scenario_tree

        def run_scenario(self):
            for _ in range(162):
                self.tree.tick_once()
            assert self.tree.status == py_trees.common.Status.SUCCESS

    provider = SimpleNamespace(set_client=lambda _: None, set_world=lambda _: None)
    monkeypatch.setitem(sys.modules, "srunner.scenariomanager.carla_data_provider",
                        SimpleNamespace(CarlaDataProvider=provider))
    monkeypatch.setitem(sys.modules, "srunner.scenariomanager.scenario_manager",
                        SimpleNamespace(ScenarioManager=Manager))
    monkeypatch.setattr(sensor_module, "CollisionSensor", lambda *_: SimpleNamespace(
        events=[], start=lambda: None, stop=lambda: None))
    monkeypatch.setattr(runner, "build_agent", lambda *_: SimpleNamespace(run_step=carla.VehicleControl))
    camera_calls = []

    class Camera:
        width, height = 960, 540

        def __init__(self, *_):
            self.frame_ids = [220]

        def __enter__(self):
            return self

        def update(self, pose):
            assert isinstance(pose, carla.Transform)
            camera_calls.append("update")

        def finish(self, final_frame):
            assert final_frame == 220
            camera_calls.append("finish")

        def __exit__(self, *_):
            camera_calls.append("close")

    monkeypatch.setattr(runner, "ChaseVideo", Camera)
    missing = iter((["lead_0"],))
    monkeypatch.setattr(runner, "ActorRegistry", lambda _: SimpleNamespace(
        capture=lambda _, tick, **opts: {
            "relative_tick": tick, "world_frame": 100 + tick,
            "missing_required_roles": next(missing, []),
            "actors": {"ego": {"box_vertices_m": box()}, "lead_0": {"box_vertices_m": box(x=24)}},
        }))
    ids = iter((1, 2))
    drain_ticks = iter(range(221, 229))
    light = SimpleNamespace(type_id="traffic.traffic_light")
    world = SimpleNamespace(
        tick=lambda: next(drain_ticks),
        get_map=lambda: None,
        get_actors=lambda: SimpleNamespace(filter=lambda _: [light]),
        get_blueprint_library=lambda: SimpleNamespace(
            find=lambda _: SimpleNamespace(set_attribute=lambda *_: None)),
        spawn_actor=lambda *_: SimpleNamespace(
            id=next(ids), type_id="vehicle.test", get_control=carla.VehicleControl,
            bounding_box=SimpleNamespace(extent=SimpleNamespace(x=2)),
            apply_control=lambda _: None, destroy=lambda: True),
        get_snapshot=lambda: SimpleNamespace(
            find=lambda _: SimpleNamespace(get_transform=carla.Transform)),
    )
    start = SimpleNamespace(transform=carla.Transform(), s=0)
    lead = SimpleNamespace(transform=carla.Transform(), s=24)
    start.next = lambda _: [lead]
    bundle = {"frames": [], "raw_collision_callbacks": []}
    runner.run_fixture(None, world, [start, SimpleNamespace(s=100)], runner.fixture_spec("nominal"),
                       bundle, video_path=Path("chase.mp4") if record_video else None)
    assert len(bundle["frames"]) == 121
    assert bundle["spawn_readiness"]["waited_frames"] == 1
    assert bundle["trigger"]["world_frame"] == 140
    assert bundle["termination"]["status"] == RunStatus.COMPLETED_HORIZON
    assert bundle["collision_drain_frames"] == list(range(221, 229))
    if record_video:
        assert camera_calls == ["update"] * 161 + ["finish", "close"]
        assert bundle["video"]["frame_count"] == 1
    else:
        assert not camera_calls and "video" not in bundle
