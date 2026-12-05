from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.execution.lifecycle import RunStatus, Termination
from src.execution.scenario_adapter import prepared_world
from src.scenarios.spec import SCHEMA, InvalidScenario, case_id, scenario_id


@pytest.fixture
def lead_brake():
    return {
        "schema": SCHEMA,
        "family": "lead_brake",
        "domain_version": "pilot-v1",
        "map": "Town01",
        "route_key": "unsurveyed-test-route",
        "ego": {
            "role": "ego",
            "blueprint": "vehicle.lincoln.mkz_2017",
            "controller": "basic_agent_0_9_16_frozen_v1",
            "target_speed_mps": 10,
        },
        "actors": [{
            "role": "lead_0", "required": True, "target_speed_mps": 8,
            "initial_bumper_gap_m": 20,
        }],
        "events": [{
            "event_id": "lead_brake_0", "actor_role": "lead_0",
            "trigger_tick": 60, "brake": 0.7,
        }],
        "simulation": {"fixed_delta_seconds": 0.05, "horizon_ticks": 400, "settling_ticks": 40},
        "execution_seed": 42,
        "termination_policy": "fixed_horizon_v1",
    }


def test_canonical_scenario_and_exact_case_identity(lead_brake):
    reordered = dict(reversed(list(lead_brake.items())))
    reordered["ego"] = {**lead_brake["ego"], "target_speed_mps": 10.0}
    reordered["execution_seed"] = 43
    assert scenario_id(lead_brake) == scenario_id(reordered)
    assert case_id(lead_brake, "a" * 64, "b" * 64) != case_id(reordered, "a" * 64, "b" * 64)


@pytest.mark.parametrize("section, field, value", [
    ("ego", "target_speed_mps", float("nan")),
    ("ego", "role", "lead_0"),
    ("simulation", "extra", True),
    ("simulation", "horizon_ticks", 60),
    ("scenario", "actors", []),
])
def test_rejects_invalid_scenarios(lead_brake, section, field, value):
    target = lead_brake if section == "scenario" else lead_brake[section]
    target[field] = value
    with pytest.raises(InvalidScenario):
        scenario_id(lead_brake)


def test_horizon_requires_initial_and_terminal_frames():
    end = Termination(RunStatus.COMPLETED_HORIZON, 3, 3, "horizon", "SUCCESS", True)
    assert end.evidence_complete(range(4))
    assert not end.evidence_complete(range(3))
    assert not end.evidence_complete([0, 1, 1, 3])


def test_early_stop_requires_condition_and_complete_sensors():
    end = Termination(RunStatus.COMPLETED_EVENT, 3, 1, "target event", "FAILURE", True)
    policy = {"allow_early_stop": True, "terminal_condition_verified": True}
    assert end.evidence_complete([0, 1], **policy)
    assert not end.evidence_complete([0, 1], allow_early_stop=True)
    assert not replace(end, sensors_complete=False).evidence_complete([0, 1], **policy)
    assert not replace(end, status=RunStatus.INTERRUPTED).evidence_complete([0, 1], **policy)


def test_world_reset_reseeds_and_restores_after_observer_failure():
    baseline = {"synchronous_mode": False, "fixed_delta_seconds": None}
    steps = []

    class World:
        def __init__(self, settings):
            self.settings = settings.copy()

        def get_settings(self):
            return SimpleNamespace(**self.settings)

        def apply_settings(self, settings):
            self.settings = vars(settings).copy()
            steps.append(("settings", settings.synchronous_mode))

        def get_map(self):
            return SimpleNamespace(name="/Game/Carla/Maps/Town01", to_opendrive=lambda: "map")

    class Client:
        world = World(baseline)

        def get_world(self):
            return self.world

        def load_world(self, town, reset_settings):
            assert town == "Town01" and reset_settings is False
            assert self.world.settings["synchronous_mode"]
            steps.append(("load", town))
            self.world = World(self.world.settings)
            return self.world

        def get_trafficmanager(self, port):
            assert port == 8000
            return SimpleNamespace(
                set_synchronous_mode=lambda enabled: steps.append(("tm_sync", enabled)),
                set_hybrid_physics_mode=lambda enabled: steps.append(("hybrid", enabled)),
                set_random_device_seed=lambda seed: steps.append(("seed", seed)),
            )

    client = Client()
    for _ in range(2):
        with pytest.raises(RuntimeError, match="observer failed"):
            with prepared_world(client, "Town01", 42, tm_port=8000) as (_, report):
                assert report["seeds"]["traffic_manager"] == steps[-1][1]
                raise RuntimeError("observer failed")
        assert client.world.settings == baseline
    assert steps[:7] == steps[7:]
    steps.clear()
    with prepared_world(client, "Town01", 42) as (_, report):
        assert report["traffic_manager_port"] is None
        assert report["traffic_manager_hybrid_physics_requested"] is None
    assert steps == [("settings", True), ("load", "Town01"), ("settings", False)]
