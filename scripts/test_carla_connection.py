import sys
import carla


def main() -> int:
    try:
        client = carla.Client("127.0.0.1", 2000)
        client.set_timeout(10.0)

        world = client.get_world()
        map_name = world.get_map().name
        actors = world.get_actors()

        print("CARLA connection: PASS")
        print(f"Server version: {client.get_server_version()}")
        print(f"Client version: {client.get_client_version()}")
        print(f"Map: {map_name}")
        print(f"Actor count: {len(actors)}")
        return 0

    except Exception as exc:
        print(f"CARLA connection: FAIL\n{exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())