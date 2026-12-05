"""Optional rendered chase view and MP4 capture for live fixture demonstrations."""

from queue import Empty, Queue
from time import monotonic


class ChaseVideo:
    def __init__(self, world, ego, path, dt):
        import carla
        import cv2
        import numpy as np

        self.carla, self.cv2, self.np = carla, cv2, np
        self.world, self.ego = world, ego
        self.path, self.dt = path, dt
        self.width, self.height = 960, 540
        self.relative = carla.Transform(carla.Location(x=-7.0, z=3.5), carla.Rotation(pitch=-12))
        self.frames = Queue()
        self.frame_ids = []
        self.sensor = None
        self.writer = None
        self.spectator = world.get_spectator()
        self.original_view = self.spectator.get_transform()

    def __enter__(self):
        if self.world.get_settings().no_rendering_mode:
            raise RuntimeError("chase video requires CARLA rendering to be enabled")
        self.writer = self.cv2.VideoWriter(
            str(self.path), self.cv2.VideoWriter_fourcc(*"mp4v"),
            1 / self.dt, (self.width, self.height),
        )
        try:
            if not self.writer.isOpened():
                raise RuntimeError("could not open the MP4 video writer")
            blueprint = self.world.get_blueprint_library().find("sensor.camera.rgb")
            for name, value in {"image_size_x": self.width, "image_size_y": self.height,
                                "fov": 90, "sensor_tick": 0}.items():
                blueprint.set_attribute(name, str(value))
            self.sensor = self.world.spawn_actor(blueprint, self.relative, attach_to=self.ego)
            self.sensor.listen(self.frames.put)
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def _write(self, frame):
        if self.frame_ids and frame.frame <= self.frame_ids[-1]:
            raise RuntimeError("camera frames arrived out of order")
        bgra = self.np.frombuffer(frame.raw_data, dtype=self.np.uint8)
        bgra = bgra.reshape((self.height, self.width, 4))
        self.writer.write(self.cv2.cvtColor(bgra, self.cv2.COLOR_BGRA2BGR))
        self.frame_ids.append(frame.frame)

    def update(self, pose=None):
        if pose is None:
            pose = self.ego.get_transform()
        location = pose.transform(self.carla.Location(x=-7.0, z=3.5))
        rotation = self.carla.Rotation(pitch=-12, yaw=pose.rotation.yaw)
        self.spectator.set_transform(self.carla.Transform(location, rotation))
        while True:
            try:
                frame = self.frames.get_nowait()
            except Empty:
                break
            self._write(frame)

    def finish(self, final_world_frame):
        """Collect trailing GPU callbacks within a bounded interval."""
        deadline = monotonic() + 2.0
        while not self.frame_ids or self.frame_ids[-1] < final_world_frame:
            try:
                frame = self.frames.get(timeout=max(0.0, deadline - monotonic()))
            except Empty:
                break
            self._write(frame)
        if not self.frame_ids:
            raise RuntimeError("the RGB camera produced no frames")

    def __exit__(self, exc_type, exc_value, exc_traceback):
        try:
            if self.sensor is not None:
                try:
                    self.sensor.stop()
                finally:
                    self.sensor.destroy()
        finally:
            self.writer.release()
            self.spectator.set_transform(self.original_view)
