from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.coverage.lead_brake import CoverageTracker, declared_input_count, input_bin
from src.controllers.snapshot_vehicles import SnapshotFleet
from src.scenarios.crossing_survey import crossing_geometry, resolve_survey_waypoints


def test_bin_edges_and_declared_denominator():
    assert [input_bin(value, [6, 8, 10, 12, 14]) for value in (6, 8, 14)] == [0, 1, 3]
    for invalid in (float("nan"), 5, 15):
        with pytest.raises(ValueError):
            input_bin(invalid, [6, 8, 10, 12, 14])
    assert declared_input_count() == 144


def test_coverage_delta_only_credits_complete_evidence(monkeypatch):
    monkeypatch.setattr("src.coverage.lead_brake.input_cells", lambda _: {"cell-a", "cell-b"})
    monkeypatch.setattr("src.coverage.lead_brake.behavior_cell", lambda *_: {"cell": "behavior-a"})
    tracker = CoverageTracker()
    incomplete = tracker.observe({"scenario": {}}, {"evidence_status": "INCONCLUSIVE"})
    assert incomplete["input_after"] == 0
    assert incomplete["pilot_observations"]["input_cells"] == ["cell-a", "cell-b"]
    assert tracker.observe({}, {"evidence_status": "INVALID"})["pilot_observations"] is None
    first = tracker.observe({"scenario": {}}, {"evidence_status": "COMPLETE"})
    repeat = tracker.observe({"scenario": {}}, {"evidence_status": "COMPLETE"})
    assert first["new_input_pairs"] == ["cell-a", "cell-b"]
    assert first["new_behavior_cells"] == ["behavior-a"]
    assert repeat["new_input_pairs"] == []
    assert repeat["input_before"] == repeat["input_after"] == 2


def test_crossing_geometry_excludes_overpasses_and_merges():
    def route(points, z=0):
        return [{"x_m": x, "y_m": y, "z_m": z} for x, y in points]

    straight = route([(-5, 0), (5, 0)])
    cross = route([(0, -5), (0, 5)])
    result = crossing_geometry(straight, cross)
    assert result["axis_angle_deg"] == pytest.approx(90)
    assert result["distance_into_junction_paths_m"] == pytest.approx([5, 5])
    assert crossing_geometry(straight, route([(0, -5), (0, 5)], z=3)) is None
    assert crossing_geometry(straight, route([(-5, 0), (7, 0)])) is None


def test_crossing_waypoint_resolver_handles_road_endpoint_without_changing_lanes():
    point = {"road_id": 46, "section_id": 0, "lane_id": -1, "s_m": 18.72,
             "x_m": 0.0, "y_m": 0.0, "z_m": 0.0, "yaw_deg": 179.0}
    transform = SimpleNamespace(location=SimpleNamespace(x=0, y=0, z=0),
                                rotation=SimpleNamespace(yaw=-179))
    waypoint = SimpleNamespace(road_id=46, section_id=0, lane_id=-1, transform=transform, s=18.719)
    carla_map = SimpleNamespace(get_waypoint_xodr=lambda road, lane, s: waypoint if s < 18.72 else None)
    route, changes = resolve_survey_waypoints(carla_map, [point], project=lambda _: None)
    assert route == [waypoint]
    assert changes == [{"index": 0, "method": "nearby_s", "surveyed_s_m": 18.72,
                        "resolved_s_m": 18.719}]
    waypoint.road_id = 16
    with pytest.raises(ValueError, match="road/section/lane"):
        resolve_survey_waypoints(carla_map, [point], project=lambda _: waypoint)


def test_basic_agent_fleet_view_uses_snapshot_state_and_keeps_both_vehicles():
    class Actor:
        type_id = "vehicle.fixture"
        box_reads = 0

        def __init__(self, actor_id):
            self.id = actor_id

        @property
        def bounding_box(self):
            self.box_reads += 1
            return "static box"

        def get_control(self):
            return "initial control"

        def apply_control(self, control):
            self.last_control = control

    ego, crossing = Actor(1), Actor(2)
    fleet = SnapshotFleet("map", {"ego": ego, "crossing_0": crossing})
    fleet.set_snapshot(SimpleNamespace(find=lambda actor_id: SimpleNamespace(
        get_transform=lambda: SimpleNamespace(location=actor_id),
        get_velocity=lambda: actor_id + 10,
    )))
    candidates = fleet.get_actors().filter("*vehicle*")
    assert [vehicle.get_location() for vehicle in candidates] == [1, 2]
    assert [vehicle.get_velocity() for vehicle in candidates] == [11, 12]
    assert all(vehicle.bounding_box == "static box" for vehicle in candidates)
    assert ego.box_reads == crossing.box_reads == 1
    candidates[0].apply_control("new control")
    assert candidates[0].get_control() == ego.last_control == "new control"


def test_crossing_reports_measured_occupancy_and_absent_arrival(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from run_cp2_crossing import conflict_intervals

    def actor(x):
        return {"present": True,
                "box_vertices_m": [[x + a, b, z] for a in (-1, 1) for b in (-1, 1) for z in (0, 1)]}

    frames = [
        {"relative_tick": 0, "actors": {"ego": actor(4), "crossing_0": actor(-5)}},
        {"relative_tick": 1, "actors": {"ego": actor(0), "crossing_0": actor(-4)}},
        {"relative_tick": 2, "actors": {"ego": actor(-4), "crossing_0": actor(-3)}},
    ]
    observed = conflict_intervals(frames, {"x_m": 0, "y_m": 0}, 0.05)
    assert observed["ego"] == {"first_occupancy_s": 0.05, "last_occupancy_s": 0.05, "occupied_ticks": [1]}
    assert observed["crossing_0"]["first_occupancy_s"] is None
