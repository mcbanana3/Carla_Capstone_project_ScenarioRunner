"""Standalone follow-camera viewer (VISUALIZATION ONLY).

This does NOT drive the simulation and does NOT tick the world. It only
moves the spectator camera to follow the ego (role_name='hero') so you
can watch a run live. Run it in a THIRD terminal while your pipeline
script (e.g. run_phase3.py) is executing.

Safe to Ctrl+C at any time; it changes nothing in the world.
"""
from __future__ import annotations

import math
import time

import carla

HOST = "127.0.0.1"
PORT = 2000

# Chase-cam geometry (metres / degrees)
BACK_DISTANCE = 6.0     # how far behind the car
HEIGHT = 3.0            # how high above the car
PITCH = -15.0           # look slightly downward


def find_hero(world):
    for v in world.get_actors().filter("vehicle.*"):
        if v.attributes.get("role_name") == "hero":
            return v
    # fallback: any vehicle, so you still see something
    vehicles = list(world.get_actors().filter("vehicle.*"))
    return vehicles[0] if vehicles else None


def chase_transform(vehicle: "carla.Actor") -> "carla.Transform":
    """Compute a spectator transform behind/above the vehicle."""
    tf = vehicle.get_transform()
    yaw_rad = math.radians(tf.rotation.yaw)

    # position behind the car along its heading
    back_x = -math.cos(yaw_rad) * BACK_DISTANCE
    back_y = -math.sin(yaw_rad) * BACK_DISTANCE

    cam_loc = carla.Location(
        x=tf.location.x + back_x,
        y=tf.location.y + back_y,
        z=tf.location.z + HEIGHT,
    )
    cam_rot = carla.Rotation(pitch=PITCH, yaw=tf.rotation.yaw, roll=0.0)
    return carla.Transform(cam_loc, cam_rot)


def main() -> None:
    client = carla.Client(HOST, PORT)
    client.set_timeout(10.0)
    world = client.get_world()          # attach to whatever is running
    spectator = world.get_spectator()

    print("Follow-cam active. Waiting for the 'hero' vehicle...")
    print("Start your run (run_phase3.py) in the other terminal.")
    print("Press Ctrl+C to stop (this changes nothing in the sim).")

    last_state = None
    try:
        while True:
            hero = find_hero(world)
            if hero is None:
                if last_state != "waiting":
                    print("[viewer] no vehicle yet...")
                    last_state = "waiting"
            else:
                spectator.set_transform(chase_transform(hero))
                if last_state != "following":
                    print(f"[viewer] following {hero.type_id} "
                          f"(role={hero.attributes.get('role_name')})")
                    last_state = "following"
            time.sleep(0.03)   # ~30 fps camera update; does NOT tick the world
    except KeyboardInterrupt:
        print("\n[viewer] stopped.")


if __name__ == "__main__":
    main()