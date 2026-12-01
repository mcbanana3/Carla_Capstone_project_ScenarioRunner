"""Standalone RGB frame capture (VISUALIZATION/EVIDENCE ONLY).

Attaches an RGB camera to the ego (role_name='hero') and saves frames
to results/demo/frames/. Does NOT tick the world or change settings.
Run in a THIRD terminal while your pipeline run executes.
"""
from __future__ import annotations

import os
import time

import carla

HOST, PORT = "127.0.0.1", 2000
OUT_DIR = os.path.join("results", "demo", "frames")
IMG_W, IMG_H = 1280, 720
SAVE_EVERY = 10          # save 1 of every N frames to avoid flooding disk


def find_hero(world):
    for v in world.get_actors().filter("vehicle.*"):
        if v.attributes.get("role_name") == "hero":
            return v
    vehicles = list(world.get_actors().filter("vehicle.*"))
    return vehicles[0] if vehicles else None


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    client = carla.Client(HOST, PORT)
    client.set_timeout(10.0)
    world = client.get_world()

    print("Waiting for hero vehicle to attach camera...")
    hero = None
    for _ in range(600):                     # wait up to ~60s
        hero = find_hero(world)
        if hero is not None:
            break
        time.sleep(0.1)
    if hero is None:
        print("No hero found. Start the run first, then this script.")
        return

    bp = world.get_blueprint_library().find("sensor.camera.rgb")
    bp.set_attribute("image_size_x", str(IMG_W))
    bp.set_attribute("image_size_y", str(IMG_H))
    bp.set_attribute("fov", "90")

    # chase mounting: behind + above, looking forward
    cam_tf = carla.Transform(carla.Location(x=-6.0, z=3.0),
                             carla.Rotation(pitch=-15.0))
    camera = world.spawn_actor(bp, cam_tf, attach_to=hero)
    print(f"Camera attached to {hero.type_id}. Saving to {OUT_DIR}\\")

    counter = {"n": 0}

    def on_image(image):
        if image.frame % SAVE_EVERY == 0:
            path = os.path.join(OUT_DIR, f"frame_{image.frame:08d}.png")
            image.save_to_disk(path)
            counter["n"] += 1

    camera.listen(on_image)

    try:
        # keep alive while the run plays; Ctrl+C to stop
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        camera.stop()
        camera.destroy()
        print(f"\nDone. Saved {counter['n']} frames to {OUT_DIR}\\")


if __name__ == "__main__":
    main()