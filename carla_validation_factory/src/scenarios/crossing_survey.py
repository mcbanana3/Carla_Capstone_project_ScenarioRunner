"""Identify geometrically crossing Town01 junction lane paths."""

import math
from itertools import combinations

from shapely.geometry import LineString

from src.scenarios.catalog import waypoint_record


def _junction_route(entry, exit_point):
    path = [entry]
    direction = (entry.road_id, entry.lane_id)
    for _ in range(100):
        current = path[-1]
        if current.transform.location.distance(exit_point.transform.location) <= 2.0:
            path.append(exit_point)
            return path
        candidates = [point for point in current.next(1.0)
                      if (point.road_id, point.lane_id) == direction]
        if len(candidates) != 1:
            return None
        path.append(candidates[0])
    return None


def _approach(point, *, before):
    approach = []
    current = point
    for _ in range(15):
        choices = current.previous(2.0) if before else current.next(2.0)
        if len(choices) != 1:
            return None
        current = choices[0]
        approach.append(current)
    if current.is_junction:
        return None
    return approach


def crossing_geometry(first, second):
    lines = [LineString([(p["x_m"], p["y_m"]) for p in path]) for path in (first, second)]
    if any(not line.is_simple for line in lines):
        return None
    point = lines[0].intersection(lines[1])
    if point.geom_type != "Point" or point.is_empty:
        return None
    offsets = [line.project(point) for line in lines]
    if any(not 1.0 < offset < line.length - 1.0 for line, offset in zip(lines, offsets)):
        return None
    vectors, heights = [], []
    for path, line, offset in zip((first, second), lines, offsets):
        before, after = line.interpolate(offset - 0.5), line.interpolate(offset + 0.5)
        vectors.append((after.x - before.x, after.y - before.y))
        closest = min(path, key=lambda p: math.hypot(p["x_m"] - point.x, p["y_m"] - point.y))
        heights.append(closest["z_m"])
    if abs(heights[0] - heights[1]) > 0.5:
        return None
    a, b = vectors
    angle = math.degrees(math.atan2(abs(a[0] * b[1] - a[1] * b[0]),
                                    abs(a[0] * b[0] + a[1] * b[1])))
    if angle < 45:
        return None
    return {"x_m": point.x, "y_m": point.y, "axis_angle_deg": angle,
            "distance_into_junction_paths_m": offsets}


def survey_crossings(carla_map, driving_lane_type):
    junctions = {}
    for waypoint in carla_map.generate_waypoints(4.0):
        if waypoint.is_junction:
            junction = waypoint.get_junction()
            junctions[junction.id] = junction
    for junction_id, junction in sorted(junctions.items()):
        pairs = sorted(junction.get_waypoints(driving_lane_type),
                       key=lambda pair: tuple((wp.road_id, wp.lane_id, wp.s) for wp in pair))
        paths = []
        for entry, exit_point in pairs:
            middle = _junction_route(entry, exit_point)
            before, after = _approach(entry, before=True), _approach(exit_point, before=False)
            if middle is not None and before is not None and after is not None:
                paths.append((middle, list(reversed(before)) + middle + after))
        for (first, first_full), (second, second_full) in combinations(paths, 2):
            conflict = crossing_geometry([waypoint_record(wp) for wp in first],
                                         [waypoint_record(wp) for wp in second])
            if conflict is not None:
                yield {"junction_id": junction_id, "conflict": conflict,
                       "ego_route": [waypoint_record(wp) for wp in first_full],
                       "crossing_route": [waypoint_record(wp) for wp in second_full]}
