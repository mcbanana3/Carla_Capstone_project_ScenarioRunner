"""Deterministic Scenario Executor: sync mode + recorder + collision sensor."""
from __future__ import annotations

import carla
import math

from src.telemetry.collector import snapshot
from src.recording.recorder import CarlaRecorder
from src.oracle.collision_sensor import CollisionSensor


class DeterministicExecutor:
    def __init__(self, config: dict, recorder_log_path: str | None = None):
        self.cfg = config
        self.recorder_log_path = recorder_log_path
        self.client = None
        self.world = None
        self.map = None
        self.tm = None
        self.ego = None
        self.recorder = None
        self.collision = None
        self._original_settings = None
        # outputs for the oracle:
        self.collision_events = []
        self.distances_to_road = []

    def connect(self) -> None:
        dt = float(self.cfg["sim"]["fixed_delta_seconds"])
        duration = float(self.cfg["sim"]["duration_seconds"])
        if not math.isfinite(dt) or not math.isfinite(duration) or dt <= 0 or duration < dt:
            raise ValueError("simulation needs a positive timestep and at least one tick")
        for key, low, high in (("throttle", 0, 1), ("brake", 0, 1), ("steer", -1, 1)):
            value = float(self.cfg["ego"][key])
            if not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"invalid ego control: {key}")
        c = self.cfg["carla"]
        self.client = carla.Client(c["host"], c["port"])
        self.client.set_timeout(c["timeout_s"])
        if self.client.get_server_version() != self.client.get_client_version():
            raise RuntimeError("CARLA client/server versions must match")
        self.world = self.client.load_world(c["town"])
        self.map = self.world.get_map()

    def _enable_sync(self) -> None:
        self._original_settings = self.world.get_settings()
        s = self.world.get_settings()
        s.synchronous_mode = True
        s.fixed_delta_seconds = self.cfg["sim"]["fixed_delta_seconds"]
        self.world.apply_settings(s)
        self.tm = self.client.get_trafficmanager()
        self.tm.set_synchronous_mode(True)
        self.tm.set_random_device_seed(int(self.cfg["sim"]["seed"]))

    def _spawn_ego(self) -> None:
        bp = self.world.get_blueprint_library().find(self.cfg["ego"]["blueprint"])
        bp.set_attribute("role_name", "hero")
        spawns = self.map.get_spawn_points()
        if not spawns:
            raise RuntimeError("No spawn points available on this map.")
        self.ego = self.world.spawn_actor(bp, spawns[0])

    def _maybe_start_recorder(self) -> None:
        rc = self.cfg.get("recording", {})
        if rc.get("enabled") and self.recorder_log_path:
            self.recorder = CarlaRecorder(self.client, self.recorder_log_path)
            self.recorder.start()

    def _dist_to_road(self) -> float:
        """Distance from ego to nearest DRIVING-lane waypoint (metres)."""
        loc = self.ego.get_location()
        wp = self.map.get_waypoint(loc, project_to_road=True,
                                   lane_type=carla.LaneType.Driving)
        if wp is None:
            return 999.0
        d = loc.distance(wp.transform.location)
        return float(d)

    def run(self) -> list:
        rows = []
        try:
            self._enable_sync()
            self._maybe_start_recorder()
            self._spawn_ego()

            self.collision = CollisionSensor(self.world, self.ego)
            self.collision.start()

            dt = float(self.cfg["sim"]["fixed_delta_seconds"])
            n_ticks = int(round(float(self.cfg["sim"]["duration_seconds"]) / dt))
            e = self.cfg["ego"]
            control = carla.VehicleControl(
                throttle=float(e["throttle"]), steer=float(e["steer"]),
                brake=float(e["brake"]),
            )

            sim_time = 0.0
            for _ in range(n_ticks):
                self.ego.apply_control(control)
                frame = self.world.tick()
                sim_time += dt
                rows.append(snapshot(frame, sim_time, self.ego))
                self.distances_to_road.append(self._dist_to_road())

            return rows
        finally:
            self.cleanup()

    def cleanup(self) -> None:
        try:
            if self.collision is not None:
                self.collision.stop()
                self.collision_events = list(self.collision.events)
                self.collision = None
        finally:
            try:
                if self.recorder is not None:
                    self.recorder.stop()
            finally:
                try:
                    if self.ego is not None:
                        self.ego.destroy()
                        self.ego = None
                finally:
                    if self.world is not None and self._original_settings:
                        self.world.apply_settings(self._original_settings)
                    if self.tm is not None:
                        self.tm.set_synchronous_mode(False)
