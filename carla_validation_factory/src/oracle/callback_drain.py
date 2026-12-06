"""Allow trailing collision callbacks to arrive outside the measurement window."""

DRAIN_TICKS = 8


def drain_collision_callbacks(world, final_frame):
    """Tick after measurement ends and return the separate collection window.

    Callers must own the world clock and keep their collision sensors listening.
    This bounds collection without claiming sparse stream completeness.
    """
    frames = []
    previous = final_frame
    for _ in range(DRAIN_TICKS):
        current = world.tick()
        if current != previous + 1:
            raise RuntimeError("collision drain requires consecutive world ticks and sole tick ownership")
        frames.append(current)
        previous = current
    return frames
