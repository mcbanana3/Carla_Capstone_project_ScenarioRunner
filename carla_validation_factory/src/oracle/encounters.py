"""Group raw collision callbacks into episodes by actor pair and frame gap."""

import math


def collision_episodes(callbacks, *, fixed_delta_seconds, max_contact_gap_s=0.5):
    if (not math.isfinite(fixed_delta_seconds) or fixed_delta_seconds <= 0
            or not math.isfinite(max_contact_gap_s) or max_contact_gap_s < 0):
        raise ValueError("invalid episode timing")
    groups = {}
    episodes = []
    for event in sorted(callbacks, key=lambda row: row["world_frame"]):
        pair = tuple(sorted((event["actor"], event["other_actor"])))
        frame, impulse = event["world_frame"], event["impulse"]
        if type(frame) is not int or frame < 0 or not math.isfinite(impulse) or impulse < 0:
            raise ValueError("invalid collision callback frame or impulse")
        if pair[0] == pair[1] or not pair[0] or not pair[1]:
            raise ValueError("collision requires two distinct actor keys")
        current = groups.get(pair)
        if current is not None:
            gap_s = (frame - current["last_world_frame"]) * fixed_delta_seconds
            if gap_s > max_contact_gap_s and not math.isclose(gap_s, max_contact_gap_s, abs_tol=1e-9):
                current = None
        if current is None:
            current = {
                "actor_pair": list(pair), "first_world_frame": frame,
                "last_world_frame": frame, "callback_count": 0, "peak_impulse": 0.0,
            }
            groups[pair] = current
            episodes.append(current)
        current["last_world_frame"] = frame
        current["callback_count"] += 1
        current["peak_impulse"] = max(current["peak_impulse"], impulse)
    return episodes
