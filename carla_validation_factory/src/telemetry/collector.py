"""Collects a synchronized telemetry snapshot for the ego vehicle each tick."""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class TelemetryRow:
    frame: int
    sim_time_s: float
    x: float
    y: float
    z: float
    yaw_deg: float
    speed_mps: float
    throttle: float
    steer: float
    brake: float

    def as_dict(self) -> dict:
        return asdict(self)


def snapshot(frame: int, sim_time_s: float, vehicle) -> TelemetryRow:
    """Read the ego vehicle state at the current tick into a TelemetryRow."""
    tf = vehicle.get_transform()
    loc = tf.location
    rot = tf.rotation
    vel = vehicle.get_velocity()
    ctrl = vehicle.get_control()

    speed = (vel.x ** 2 + vel.y ** 2 + vel.z ** 2) ** 0.5

    return TelemetryRow(
        frame=frame,
        sim_time_s=round(sim_time_s, 4),
        x=round(loc.x, 4),
        y=round(loc.y, 4),
        z=round(loc.z, 4),
        yaw_deg=round(rot.yaw, 4),
        speed_mps=round(speed, 4),
        throttle=round(ctrl.throttle, 4),
        steer=round(ctrl.steer, 4),
        brake=round(ctrl.brake, 4),
    )