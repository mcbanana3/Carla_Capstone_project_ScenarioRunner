"""Synchronous CARLA setup for a dedicated Phase 7 simulator."""

from contextlib import contextmanager
import hashlib
import math
import random


def derive_seeds(execution_seed):
    if type(execution_seed) is not int or not 0 <= execution_seed < 2**32:
        raise ValueError("execution seed must be uint32")
    return {
        name: int.from_bytes(
            hashlib.sha256(f"cp2-v1:{execution_seed}:{name}".encode()).digest()[:4], "big"
        )
        for name in ("python", "numpy", "scenario", "controller", "traffic_manager")
    }


@contextmanager
def prepared_world(client, town, execution_seed, *, dt=0.05, tm_port=None):
    """Reset world settings and random streams. The scenario manager advances time."""
    import numpy as np

    substep_seconds, max_substeps = 0.01, 10
    if not math.isfinite(dt) or not 0 < dt <= substep_seconds * max_substeps:
        raise ValueError("fixed timestep exceeds physics substep capacity")
    seeds = derive_seeds(execution_seed)
    world = client.get_world()
    original = world.get_settings()
    settings = world.get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = dt
    settings.substepping = True
    settings.max_substep_delta_time = substep_seconds
    settings.max_substeps = max_substeps
    python_state, numpy_state = random.getstate(), np.random.get_state()
    tm = None
    try:
        world.apply_settings(settings)
        world = client.load_world(town, False)
        observed = world.get_settings()
        carla_map = world.get_map()
        if (
            carla_map.name.rsplit("/", 1)[-1] != town
            or not observed.synchronous_mode
            or not observed.substepping
            or not math.isclose(observed.fixed_delta_seconds or 0, dt, abs_tol=1e-7)
            or not math.isclose(observed.max_substep_delta_time, substep_seconds, abs_tol=1e-7)
            or observed.max_substeps != max_substeps
        ):
            raise RuntimeError("map or physics settings differ after reload")
        if tm_port is not None:
            tm = client.get_trafficmanager(tm_port)
            tm.set_synchronous_mode(True)
            tm.set_hybrid_physics_mode(False)
            tm.set_random_device_seed(seeds["traffic_manager"])
        random.seed(seeds["python"])
        np.random.seed(seeds["numpy"])
        yield world, {
            "map": carla_map.name,
            "opendrive_sha256": hashlib.sha256(carla_map.to_opendrive().encode()).hexdigest(),
            "fixed_delta_seconds": observed.fixed_delta_seconds,
            "max_substep_delta_time": observed.max_substep_delta_time,
            "max_substeps": observed.max_substeps,
            "traffic_manager_port": tm_port,
            "traffic_manager_hybrid_physics_requested": False if tm is not None else None,
            "execution_seed": execution_seed,
            "seeds": seeds,
        }
    finally:
        random.setstate(python_state)
        np.random.set_state(numpy_state)
        try:
            if tm is not None:
                tm.set_synchronous_mode(False)
        finally:
            client.get_world().apply_settings(original)
