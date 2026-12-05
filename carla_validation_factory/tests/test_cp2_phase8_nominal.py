from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.controllers.basic_agent import speed_kmh
from src.scenarios.catalog import straight_lane_candidates


def test_basic_agent_speed_units():
    assert speed_kmh(10.0) == 36.0
    with pytest.raises(ValueError):
        speed_kmh(float("nan"))


@pytest.mark.parametrize("junction, yaw, branches, expected", [
    (False, -179.0, 1, True),
    (True, -179.0, 1, False),
    (False, -160.0, 1, False),
    (False, -179.0, 2, False),
])
def test_straight_route_filters(junction, yaw, branches, expected):
    def point(s, heading, is_junction):
        return SimpleNamespace(
            road_id=1, section_id=0, lane_id=-1, s=s, is_junction=is_junction,
            lane_type=SimpleNamespace(name="Driving"),
            transform=SimpleNamespace(rotation=SimpleNamespace(yaw=heading)),
        )

    start, end = point(0, 179.0, False), point(2, yaw, junction)
    start.next = lambda _: [end] * branches
    carla_map = SimpleNamespace(generate_waypoints=lambda _: [start])
    assert list(straight_lane_candidates(carla_map, length_m=2.0)) == ([[start, end]] if expected else [])
