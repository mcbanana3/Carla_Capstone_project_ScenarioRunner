"""Survey a straight Town01 route and run a solo BasicAgent smoke."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import traceback
from types import SimpleNamespace

from run_cp2_phase7 import FACTORY, REPO, RPC_TIMEOUT_SECONDS, git, source_hashes
from src.controllers.basic_agent import build_agent, speed_kmh
from src.execution.scenario_adapter import prepared_world
from src.provenance.hashing import sha256_file
from src.recording.chase_video import ChaseVideo
from src.scenarios.catalog import straight_lane_candidates, waypoint_record
from src.telemetry.collector import snapshot
from src.telemetry.writer import make_run_dir, write_telemetry


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def run_nominal(world, setup, folder, report, client, *, record_video=False):
    import carla
    import py_trees
    from srunner.scenariomanager.carla_data_provider import CarlaDataProvider
    from srunner.scenariomanager.scenario_manager import ScenarioManager
    from src.oracle.collision_sensor import CollisionSensor

    carla_map = world.get_map()
    route = next(straight_lane_candidates(carla_map), None)
    if route is None:
        raise RuntimeError("no 100 m unbranched straight lane was found")
    points = [waypoint_record(point) for point in route]
    route_path = folder / "route.json"
    write_json(route_path, {"map": setup["map"], "opendrive_sha256": setup["opendrive_sha256"],
                            "spacing_m": 2.0, "waypoints": points})

    blueprint = world.get_blueprint_library().find("vehicle.lincoln.mkz_2017")
    blueprint.set_attribute("role_name", "ego")
    spawn = route[0].transform
    spawn.location.z += 0.35
    ego = world.spawn_actor(blueprint, spawn)
    collision = CollisionSensor(world, ego)
    rows = []
    target_speed = 10.0
    dt = setup["fixed_delta_seconds"]
    report["target_speed_mps"] = target_speed
    report["target_speed_kmh"] = speed_kmh(target_speed)
    report["controller"] = "basic_agent_0_9_16_frozen_v1"
    resources = ExitStack()
    video = None
    try:
        collision.start()
        if record_video:
            video = resources.enter_context(ChaseVideo(world, ego, folder / "chase.mp4", dt))
        agent = build_agent(ego, route, target_speed, dt)

        class Drive(py_trees.behaviour.Behaviour):
            def __init__(self):
                super().__init__("Phase 8 solo BasicAgent")
                self.arrival_tick = None
                self.start_time = None

            def update(self):
                current = world.get_snapshot()
                if self.start_time is None:
                    self.start_time = current.timestamp.elapsed_seconds
                tick = len(rows)
                rows.append(snapshot(current.frame, current.timestamp.elapsed_seconds - self.start_time, ego))
                if video is not None:
                    video.update()
                if collision.events or tick >= 600:
                    return py_trees.common.Status.FAILURE
                if self.arrival_tick is not None:
                    if tick - self.arrival_tick >= 20:
                        return py_trees.common.Status.SUCCESS
                    ego.apply_control(carla.VehicleControl(brake=1.0))
                else:
                    control = agent.run_step()
                    if agent.done() and ego.get_location().distance(route[-1].transform.location) <= 5.0:
                        self.arrival_tick = tick
                        control = carla.VehicleControl(brake=1.0)
                    ego.apply_control(control)
                return py_trees.common.Status.RUNNING

        drive = Drive()
        manager = ScenarioManager(sync_mode=True, timeout=RPC_TIMEOUT_SECONDS + 5.0)
        CarlaDataProvider.set_client(client)
        CarlaDataProvider.set_world(world)
        try:
            manager.load_scenario(SimpleNamespace(
                scenario_tree=drive, ego_vehicles=[ego], other_actors=[], terminate=lambda: None,
            ))
            manager.run_scenario()
        except (Exception, KeyboardInterrupt):
            manager.stop_scenario()
            manager.cleanup()
            raise
        report["arrival_tick"] = drive.arrival_tick
        report["tree_status"] = drive.status.name
        if video is not None:
            video.finish(rows[-1].frame)
    finally:
        try:
            resources.close()
        finally:
            try:
                collision.stop()
            finally:
                ego.destroy()
                write_telemetry(str(folder), rows)
                write_json(folder / "collision_callbacks.json", collision.events)

    report["snapshot_count"] = len(rows)
    report["maximum_speed_mps"] = max((row.speed_mps for row in rows), default=None)
    report["collision_callbacks"] = len(collision.events)
    report["collision_measurement"] = "Observed callbacks for engineering smoke; callback completeness unverified"
    report["artifact_sha256"] = {
        name: sha256_file(folder / name)
        for name in ("route.json", "telemetry.csv", "collision_callbacks.json")
    }
    if video is not None:
        report["artifact_sha256"]["chase.mp4"] = sha256_file(folder / "chase.mp4")
        report["video"] = {
            "file": "chase.mp4", "frames": len(video.frame_ids), "fps": 1 / dt,
            "resolution": [video.width, video.height], "world_frame_ids": video.frame_ids,
        }
    if (report["tree_status"] != "SUCCESS" or collision.events or
            any(b.frame != a.frame + 1 for a, b in zip(rows, rows[1:]))):
        raise RuntimeError("solo route did not complete cleanly with consecutive frames")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carla-root", type=Path, required=True)
    parser.add_argument("--record-video", action="store_true",
                        help="Follow the ego in the CARLA GUI and save an RGB chase MP4")
    args = parser.parse_args()
    agents_root = args.carla_root.resolve() / "PythonAPI" / "carla"
    sys.path[:0] = [str(REPO / "scenario_runner"), str(agents_root)]
    _, output = make_run_dir(str(FACTORY / "results/cp2/phase8"))
    folder = Path(output)
    report_path = folder / "nominal_report.json"
    report = {"schema": "carla_validation_factory/cp2-phase8-nominal/v1"}
    try:
        import carla

        report["commit"] = git("rev-parse", "HEAD")
        report["dirty"] = bool(git("status", "--porcelain"))
        report["agent_source_sha256"] = source_hashes(agents_root / "agents")
        report["code_sha256"] = {
            str(path.relative_to(REPO).as_posix()): sha256_file(path)
            for path in (Path(__file__).resolve(), FACTORY / "src/scenarios/catalog.py",
                         FACTORY / "src/controllers/basic_agent.py",
                         FACTORY / "src/execution/scenario_adapter.py",
                         FACTORY / "src/recording/chase_video.py")
        }
        client = carla.Client("127.0.0.1", 2000)
        client.set_timeout(RPC_TIMEOUT_SECONDS)
        report["carla_versions"] = [client.get_client_version(), client.get_server_version()]
        if report["carla_versions"] != ["0.9.16", "0.9.16"]:
            raise RuntimeError("expected CARLA client and server 0.9.16")
        with prepared_world(client, "Town01", 42) as (world, setup):
            report["setup"] = setup
            run_nominal(world, setup, folder, report, client, record_video=args.record_video)
        report["status"] = "PASS"
    except (Exception, KeyboardInterrupt):
        report["status"] = "FAIL"
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        write_json(report_path, report)
        print(f"Phase 8 nominal report: {report_path}")


if __name__ == "__main__":
    main()
