"""Attaches a CARLA collision sensor to the ego and records events.

The collision sensor fires a callback whenever the ego contacts another
actor or static geometry (e.g. a wall). We store a compact record per event.
"""
from __future__ import annotations

import carla


class CollisionSensor:
    def __init__(self, world, ego):
        self.world = world
        self.ego = ego
        self.sensor = None
        self.events = []       # list of dicts

    def start(self) -> None:
        bp = self.world.get_blueprint_library().find("sensor.other.collision")
        self.sensor = self.world.spawn_actor(
            bp, carla.Transform(), attach_to=self.ego
        )
        self.sensor.listen(self._on_collision)

    def _on_collision(self, event) -> None:
        imp = event.normal_impulse
        intensity = (imp.x ** 2 + imp.y ** 2 + imp.z ** 2) ** 0.5
        other = event.other_actor
        self.events.append({
            "frame": event.frame,
            "other_actor_id": other.id if other else None,
            "other_type": other.type_id if other else "static",
            "impulse": round(intensity, 4),
        })

    def stop(self) -> None:
        if self.sensor is not None:
            self.sensor.stop()
            self.sensor.destroy()
            self.sensor = None