"""Select a straight, directed CARLA lane for the initial CP2 fixture."""


def straight_lane_candidates(carla_map, *, spacing_m=2.0, length_m=100.0):
    """Yield deterministic routes with no branches, junctions or lane changes."""
    if spacing_m <= 0 or length_m < spacing_m:
        raise ValueError("route length must be at least one positive sampling interval")
    starts = sorted(carla_map.generate_waypoints(spacing_m),
                    key=lambda wp: (wp.road_id, wp.section_id, wp.lane_id, wp.s))
    for start in starts:
        if start.is_junction or start.lane_type.name != "Driving":
            continue
        lane = (start.road_id, start.section_id, start.lane_id)
        yaw = start.transform.rotation.yaw
        route = [start]
        for _ in range(int(length_m / spacing_m)):
            successors = route[-1].next(spacing_m)
            if len(successors) != 1:
                break
            point = successors[0]
            heading_change = (point.transform.rotation.yaw - yaw + 180) % 360 - 180
            if (point.is_junction or abs(heading_change) > 5
                    or (point.road_id, point.section_id, point.lane_id) != lane):
                break
            route.append(point)
        else:
            yield route


def waypoint_record(waypoint):
    transform = waypoint.transform
    return {
        "road_id": waypoint.road_id,
        "section_id": waypoint.section_id,
        "lane_id": waypoint.lane_id,
        "s_m": waypoint.s,
        "lane_width_m": waypoint.lane_width,
        "x_m": transform.location.x,
        "y_m": transform.location.y,
        "z_m": transform.location.z,
        "yaw_deg": transform.rotation.yaw,
    }
