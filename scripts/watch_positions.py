import time
import carla

client = carla.Client("127.0.0.1", 2000)
client.set_timeout(10.0)
world = client.get_world()

print("Watching for vehicles... start the scenario now in the other terminal.")
for i in range(120):  # ~120 seconds
    vehicles = world.get_actors().filter("vehicle.*")
    if len(vehicles) == 0:
        print(f"[{i:3d}s] no vehicles yet...")
    else:
        for v in vehicles:
            loc = v.get_location()
            vel = v.get_velocity()
            speed = (vel.x**2 + vel.y**2 + vel.z**2) ** 0.5
            role = v.attributes.get("role_name", "")
            print(f"[{i:3d}s] {v.type_id:28s} role={role:8s} "
                  f"pos=({loc.x:7.1f},{loc.y:7.1f}) speed={speed:5.2f} m/s")
    time.sleep(1.0)