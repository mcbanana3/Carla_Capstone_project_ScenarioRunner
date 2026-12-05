"""Vehicle data used by BasicAgent in a closed two-vehicle fixture."""

from fnmatch import fnmatchcase


class SnapshotFleet:
    def __init__(self, carla_map, actors, *, traffic_lights=()):
        self.map = carla_map
        self.vehicles = {role: SnapshotVehicle(self, actor) for role, actor in actors.items()}
        self.traffic_lights = tuple(traffic_lights)

    def get_map(self):
        return self.map

    def get_actors(self):
        return self

    def filter(self, pattern):
        return [actor for actor in (*self.vehicles.values(), *self.traffic_lights)
                if fnmatchcase(actor.type_id, pattern)]

    def set_snapshot(self, snapshot):
        for vehicle in self.vehicles.values():
            vehicle.sample = snapshot.find(vehicle.id)


class SnapshotVehicle:
    def __init__(self, fleet, actor):
        self.fleet = fleet
        self.actor = actor
        self.id = actor.id
        self.type_id = actor.type_id
        self.bounding_box = actor.bounding_box
        self.control = actor.get_control()
        self.sample = None

    def get_world(self):
        return self.fleet

    def get_transform(self):
        return (self.sample if self.sample is not None else self.actor).get_transform()

    def get_location(self):
        return self.get_transform().location

    def get_velocity(self):
        return (self.sample if self.sample is not None else self.actor).get_velocity()

    def get_control(self):
        return self.control

    def apply_control(self, control):
        self.actor.apply_control(control)
        self.control = control
