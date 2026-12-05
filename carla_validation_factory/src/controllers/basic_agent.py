"""Fixed BasicAgent options shared by the CP2 route fixtures."""

import math


def speed_kmh(speed_mps):
    if not math.isfinite(speed_mps) or speed_mps <= 0:
        raise ValueError("target speed must be finite and positive")
    return 3.6 * speed_mps


def build_agent(vehicle, route, target_speed_mps, fixed_delta_seconds):
    from agents.navigation.basic_agent import BasicAgent
    from agents.navigation.local_planner import RoadOption

    agent = BasicAgent(
        vehicle,
        target_speed=speed_kmh(target_speed_mps),
        opt_dict={"dt": fixed_delta_seconds, "ignore_traffic_lights": False,
                  "ignore_vehicles": False, "ignore_stop_signs": False},
    )
    agent.set_global_plan([(waypoint, RoadOption.LANEFOLLOW) for waypoint in route])
    return agent
