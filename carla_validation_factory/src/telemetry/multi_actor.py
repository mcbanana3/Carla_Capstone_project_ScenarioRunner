"""Role-aligned actor observations from one CARLA world snapshot."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ActorBinding:
    role: str
    actor: object
    required: bool = True


def _xyz(vector):
    return [vector.x, vector.y, vector.z]


class ActorRegistry:
    def __init__(self, bindings):
        self.bindings = tuple(sorted(bindings, key=lambda binding: binding.role))
        roles = {binding.role for binding in self.bindings}
        actor_ids = {binding.actor.id for binding in self.bindings}
        if len(roles) != len(self.bindings) or len(actor_ids) != len(self.bindings) or "" in roles:
            raise ValueError("actor roles and IDs must be unique and roles nonempty")
        if not any(binding.role == "ego" and binding.required for binding in self.bindings):
            raise ValueError("ego must be a required role")
        self._bounding_boxes = {}

    def capture(self, snapshot, tick, *, applied_controls=None):
        """Capture state at tick. Controls are commands applied before this snapshot."""
        applied_controls = applied_controls or {}
        states = {}
        missing = []
        for binding in self.bindings:
            actor_id = binding.actor.id
            sample = snapshot.find(actor_id)
            state = {
                "actor_id": actor_id, "type_id": binding.actor.type_id,
                "required": binding.required, "present": sample is not None,
            }
            if sample is None:
                if binding.required:
                    missing.append(binding.role)
            else:
                if actor_id not in self._bounding_boxes:
                    self._bounding_boxes[actor_id] = binding.actor.bounding_box
                transform = sample.get_transform()
                rotation = transform.rotation
                state.update({
                    "position_m": _xyz(transform.location),
                    "rotation_deg": {"pitch": rotation.pitch, "yaw": rotation.yaw, "roll": rotation.roll},
                    "velocity_mps": _xyz(sample.get_velocity()),
                    "acceleration_mps2": _xyz(sample.get_acceleration()),
                    "box_vertices_m": [
                        _xyz(vertex) for vertex in self._bounding_boxes[actor_id].get_world_vertices(transform)
                    ],
                    "applied_control": applied_controls.get(binding.role),
                })
            states[binding.role] = state
        return {
            "relative_tick": tick, "world_frame": snapshot.frame,
            "world_time_s": snapshot.timestamp.elapsed_seconds,
            "actors": states, "missing_required_roles": missing,
        }
