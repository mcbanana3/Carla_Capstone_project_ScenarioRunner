"""Compute vehicle separation from saved world-space bounding boxes."""

import math

from shapely.geometry import MultiPoint


def _footprint(vertices):
    if len(vertices) != 8 or any(
        len(point) != 3 or not all(math.isfinite(coord) for coord in point) for point in vertices
    ):
        raise ValueError("expected eight finite 3D bounding-box vertices")
    hull = MultiPoint([(x, y) for x, y, _ in vertices]).convex_hull
    if hull.area <= 0:
        raise ValueError("bounding box has degenerate planar footprint")
    heights = [z for _, _, z in vertices]
    return hull, min(heights), max(heights)


def surface_gap_m(first_vertices, second_vertices):
    """Return planar edge separation, or None when their height intervals do not overlap."""
    first, first_low, first_high = _footprint(first_vertices)
    second, second_low, second_high = _footprint(second_vertices)
    if first_high < second_low or second_high < first_low:
        return None
    return first.distance(second)


def following_ttc_s(bumper_gap_m, closing_speed_mps):
    """Same-lane TTC after the caller establishes longitudinal roles and gap."""
    if not all(math.isfinite(value) for value in (bumper_gap_m, closing_speed_mps)) or bumper_gap_m < 0:
        raise ValueError("TTC requires a finite nonnegative gap and finite closing speed")
    if closing_speed_mps <= 0:
        return None
    return bumper_gap_m / closing_speed_mps
