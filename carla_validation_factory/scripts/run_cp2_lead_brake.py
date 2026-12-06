"""Run a Town01 lead-braking engineering fixture and save Phase 9 evidence."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
import traceback
from types import SimpleNamespace

from run_cp2_phase7 import FACTORY, REPO, RPC_TIMEOUT_SECONDS, git
from run_cp2_phase8_nominal import write_json
from build_cp2_coverage_demo import annotate_run
from src.controllers.basic_agent import build_agent
from src.controllers.snapshot_vehicles import SnapshotFleet
from src.execution.lifecycle import RunStatus, Termination
from src.execution.scenario_adapter import prepared_world
from src.oracle.geometry import surface_gap_m
from src.oracle.callback_drain import drain_collision_callbacks
from src.oracle.multi_actor import assess_interactions
from src.provenance.hashing import sha256_file
from src.recording.chase_video import ChaseVideo
from src.scenarios.spec import SCHEMA, scenario_id, validate_lead_brake
from src.telemetry.multi_actor import ActorBinding, ActorRegistry
from src.telemetry.writer import make_run_dir


def fixture_spec(variant):
    stress = variant == "stress"
    return validate_lead_brake({
        "schema": SCHEMA, "family": "lead_brake", "domain_version": "pilot-v1",
        "map": "Town01", "route_key": "town01_road1_lane-1_s0-100",
        "ego": {"role": "ego", "blueprint": "vehicle.lincoln.mkz_2017",
                "controller": "basic_agent_0_9_16_frozen_v1", "target_speed_mps": 12 if stress else 9},
        "actors": [{"role": "lead_0", "required": True, "target_speed_mps": 7,
                    "initial_bumper_gap_m": 8 if stress else 20}],
        "events": [{"event_id": "lead_brake_0", "actor_role": "lead_0",
                    "trigger_tick": 40, "brake": 1.0 if stress else 0.5}],
        "simulation": {"fixed_delta_seconds": 0.05, "horizon_ticks": 120, "settling_ticks": 40},
        "execution_seed": 42, "termination_policy": "fixed_horizon_v1",
    })


def run_fixture(client, world, route, spec, bundle, *, video_path=None):
    import carla
    import py_trees
    from srunner.scenariomanager.carla_data_provider import CarlaDataProvider
    from srunner.scenariomanager.scenario_manager import ScenarioManager
    from src.oracle.collision_sensor import CollisionSensor

    config = spec["simulation"]
    event = spec["events"][0]
    lead_spec = spec["actors"][0]
    dt = config["fixed_delta_seconds"]
    horizon = config["horizon_ticks"]
    frames = bundle["frames"]
    cars, sensors = {}, {}
    manager = None
    video = None
    status = RunStatus.SPAWN_ERROR
    reason = "actor or sensor setup did not complete"
    tree_status = "INVALID"

    def spawn(role, waypoint):
        blueprint = world.get_blueprint_library().find(spec["ego"]["blueprint"])
        blueprint.set_attribute("role_name", role)
        transform = waypoint.transform
        transform.location.z += 0.35
        cars[role] = world.spawn_actor(blueprint, transform)

    try:
        spawn("ego", route[0])
        # Both actors use the same vehicle blueprint on one straight lane.
        gap = lead_spec["initial_bumper_gap_m"]
        lead_position = route[0].next(gap + 2 * cars["ego"].bounding_box.extent.x)
        if len(lead_position) != 1:
            raise RuntimeError("lead spawn is not uniquely resolved on the surveyed lane")
        spawn("lead_0", lead_position[0])
        fleet = SnapshotFleet(world.get_map(), cars,
                              traffic_lights=world.get_actors().filter("*traffic_light*"))
        registry = ActorRegistry(ActorBinding(role, actor) for role, actor in fleet.vehicles.items())
        bundle["controller_vehicle_source"] = "Same-tick snapshots and cached bounding boxes for the fixture fleet"
        for role, actor in cars.items():
            sensors[role] = CollisionSensor(world, actor)
            sensors[role].start()
        agents = {
            "ego": build_agent(fleet.vehicles["ego"], route, spec["ego"]["target_speed_mps"], dt),
            "lead_0": build_agent(fleet.vehicles["lead_0"], [wp for wp in route if wp.s > lead_position[0].s],
                                  lead_spec["target_speed_mps"], dt),
        }
        if video_path is not None:
            video = ChaseVideo(world, cars["ego"], video_path, dt).__enter__()

        class Drive(py_trees.behaviour.Behaviour):
            def __init__(self):
                super().__init__("Town01 lead braking")
                self.relative_tick = -config["settling_ticks"]
                self.controls = {}
                self.waited_for_spawn_frames = 0
                self.spawn_ready = False

            def update(self):
                nonlocal status, reason
                snapshot = world.get_snapshot()
                frame = registry.capture(snapshot, self.relative_tick, applied_controls=self.controls)
                if frame["missing_required_roles"]:
                    if not self.spawn_ready and self.waited_for_spawn_frames < 10:
                        self.waited_for_spawn_frames += 1
                        return py_trees.common.Status.RUNNING
                    bundle["missing_actor_frame"] = frame
                    status, reason = RunStatus.SENSOR_ERROR, "required actor missing from snapshot"
                    return py_trees.common.Status.FAILURE
                if not self.spawn_ready:
                    self.spawn_ready = True
                    bundle["spawn_readiness"] = {
                        "world_frame": frame["world_frame"],
                        "waited_frames": self.waited_for_spawn_frames,
                    }
                fleet.set_snapshot(snapshot)
                if video is not None:
                    video.update(fleet.vehicles["ego"].get_transform())
                if self.relative_tick == -config["settling_ticks"]:
                    states = frame["actors"]
                    opening_gap = surface_gap_m(states["ego"]["box_vertices_m"],
                                                states["lead_0"]["box_vertices_m"])
                    bundle["initial_surface_gap_m"] = opening_gap
                    if opening_gap is None or opening_gap <= 0:
                        status, reason = RunStatus.INVALID_SPEC, "invalid initial actor separation"
                        return py_trees.common.Status.FAILURE
                if self.relative_tick >= 0:
                    frames.append(frame)
                if self.relative_tick <= 0 and any(sensor.events for sensor in sensors.values()):
                    status, reason = RunStatus.INVALID_SPEC, "collision callback during settling"
                    return py_trees.common.Status.FAILURE
                if self.relative_tick == horizon:
                    status, reason = RunStatus.COMPLETED_HORIZON, "planned horizon reached"
                    return py_trees.common.Status.SUCCESS
                if self.relative_tick == event["trigger_tick"]:
                    bundle["trigger"] = {**event, "world_frame": frame["world_frame"],
                                         "application": "control advances this frame to the next"}
                controls = {}
                for role, agent in agents.items():
                    if role == "lead_0" and self.relative_tick >= event["trigger_tick"]:
                        control = carla.VehicleControl(brake=event["brake"])
                    else:
                        control = agent.run_step()
                    fleet.vehicles[role].apply_control(control)
                    controls[role] = {"throttle": control.throttle, "steer": control.steer,
                                      "brake": control.brake}
                self.controls = controls
                self.relative_tick += 1
                return py_trees.common.Status.RUNNING

        drive = Drive()
        status, reason = RunStatus.SERVER_ERROR, "scenario execution did not complete"
        manager = ScenarioManager(sync_mode=True, timeout=RPC_TIMEOUT_SECONDS + 5.0)
        CarlaDataProvider.set_client(client)
        CarlaDataProvider.set_world(world)
        try:
            manager.load_scenario(SimpleNamespace(
                scenario_tree=drive, ego_vehicles=[cars["ego"]], other_actors=[cars["lead_0"]],
                terminate=lambda: None,
            ))
            manager.run_scenario()
        except BaseException:
            manager.stop_scenario()
            manager.cleanup()
            raise
        finally:
            tree_status = drive.status.name
        if video is not None and frames:
            video.finish(frames[-1]["world_frame"])
        if status == RunStatus.COMPLETED_HORIZON and frames:
            bundle["collision_drain_frames"] = drain_collision_callbacks(world, frames[-1]["world_frame"])
    finally:
        roles_by_id = {actor.id: role for role, actor in cars.items()}
        cleanup_errors = []
        if video is not None:
            try:
                video.__exit__(None, None, None)
            except Exception as exc:
                cleanup_errors.append(f"chase camera: {exc}")
            if video.frame_ids:
                bundle["video"] = {
                    "file": video_path.name, "fps": 1 / dt,
                    "resolution": [video.width, video.height],
                    "frame_count": len(video.frame_ids), "world_frame_ids": video.frame_ids,
                }
        for role, sensor in sensors.items():
            try:
                sensor.stop()
            except Exception as exc:
                cleanup_errors.append(f"{role} sensor: {exc}")
            for raw in sensor.events:
                other = roles_by_id.get(raw["other_actor_id"], f"external:{raw['other_actor_id']}")
                bundle["raw_collision_callbacks"].append({**raw, "actor": role,
                    "other_actor": other, "world_frame": raw["frame"]})
        for role, actor in reversed(list(cars.items())):
            try:
                if not actor.destroy():
                    cleanup_errors.append(f"{role} actor: destroy returned false")
            except Exception as exc:
                cleanup_errors.append(f"{role} actor: {exc}")
        measured = {row["world_frame"] for row in frames}
        bundle["collision_callbacks"] = [
            event for event in bundle["raw_collision_callbacks"] if event["world_frame"] in measured
        ]
        bundle["cleanup_errors"] = cleanup_errors
        bundle["termination"] = asdict(Termination(
            status, horizon, frames[-1]["relative_tick"] if frames else None,
            reason, tree_status, False,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carla-root", type=Path, required=True)
    parser.add_argument("--route", type=Path, required=True, help="Verified Phase 8 route.json")
    parser.add_argument("--variant", choices=("nominal", "stress"), default="nominal")
    parser.add_argument("--scenario", type=Path, help="Validated Phase 11 scenario JSON")
    parser.add_argument("--output-dir", type=Path, help="New directory for this run's artifacts")
    parser.add_argument("--record-video", action="store_true",
                        help="Follow the ego and save raw and metric-overlay chase MP4s")
    args = parser.parse_args()
    sys.path[:0] = [str(REPO / "scenario_runner"),
                   str(args.carla_root.resolve() / "PythonAPI" / "carla")]
    spec = (validate_lead_brake(json.loads(args.scenario.read_text(encoding="utf-8")))
            if args.scenario else fixture_spec(args.variant))
    variant = "generated" if args.scenario else args.variant
    if args.output_dir:
        directory = args.output_dir
        directory.mkdir(parents=True, exist_ok=False)
    else:
        _, output = make_run_dir(str(FACTORY / "results/cp2/phase9"))
        directory = Path(output)
    evidence_path = directory / "interaction_evidence.json"
    report_path = directory / "lead_brake_report.json"
    bundle = {
        "schema": "carla_validation_factory/interaction_evidence/v2", "scenario": spec,
        "scenario_id": scenario_id(spec), "fixed_delta_seconds": spec["simulation"]["fixed_delta_seconds"],
        "frames": [], "collision_callbacks": [], "raw_collision_callbacks": [],
        "sensor_completion_note": "Sparse sensor callback completeness is pending live validation",
    }
    report = {"variant": variant, "status": "FAIL"}
    try:
        import carla

        report["repository_commit"] = git("rev-parse", "HEAD")
        route_data = json.loads(args.route.read_text(encoding="utf-8"))
        report["route_sha256"] = sha256_file(args.route)
        client = carla.Client("127.0.0.1", 2000)
        client.set_timeout(RPC_TIMEOUT_SECONDS)
        if (client.get_client_version(), client.get_server_version()) != ("0.9.16", "0.9.16"):
            raise RuntimeError("expected CARLA client and server 0.9.16")
        with prepared_world(client, spec["map"], spec["execution_seed"]) as (world, setup):
            bundle["setup"] = setup
            if route_data["opendrive_sha256"] != setup["opendrive_sha256"]:
                raise RuntimeError("route map fingerprint differs from live Town01")
            points = route_data["waypoints"]
            if len(points) != 51 or any(
                (point["road_id"], point["section_id"], point["lane_id"]) != (1, 0, -1)
                for point in points
            ):
                raise RuntimeError("expected the verified Phase 8 road 1, lane -1 route")
            carla_map = world.get_map()
            route = [carla_map.get_waypoint_xodr(point["road_id"], point["lane_id"], point["s_m"])
                     for point in points]
            if any(point is None or point.is_junction for point in route):
                raise RuntimeError("could not resolve all surveyed waypoints")
            run_fixture(client, world, route, spec, bundle,
                        video_path=directory / "chase.mp4" if args.record_video else None)
        observations = assess_interactions(
            bundle["frames"], bundle["collision_callbacks"], Termination(**bundle["termination"]),
            fixed_delta_seconds=bundle["fixed_delta_seconds"],
        )
        report["observations"] = observations
        report["snapshot_count"] = len(bundle["frames"])
        report["trigger"] = bundle.get("trigger")
        expected_ticks = range(spec["simulation"]["horizon_ticks"] + 1)
        actual_ticks = [row["relative_tick"] for row in bundle["frames"]]
        if (bundle["termination"]["status"] != RunStatus.COMPLETED_HORIZON
                or report["trigger"] is None or bundle["cleanup_errors"]
                or actual_ticks != list(expected_ticks)
                or observations["evidence_status"] == "INVALID"):
            terminal = bundle["termination"]
            raise RuntimeError(
                f"lead-braking checks failed ({terminal['status']}: {terminal['reason']}; "
                f"snapshots={len(actual_ticks)}; evidence={observations['evidence_status']})"
            )
        report["status"] = "ENGINEERING_RUN_COMPLETE"
        if args.record_video:
            if "video" not in bundle:
                raise RuntimeError("metric video requested but the camera produced no footage")
            try:
                overlay_path = directory / "chase_metrics.mp4"
                report["overlay"] = annotate_run(
                    directory, overlay_path, bundle["video"], bundle, observations, variant,
                )
            except Exception as exc:
                report["overlay_error"] = f"{type(exc).__name__}: {exc}"
                raise
            print(f"Annotated live-run video: {overlay_path}")
    except (Exception, KeyboardInterrupt):
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        write_json(evidence_path, bundle)
        report["evidence_sha256"] = sha256_file(evidence_path)
        if "video" in bundle:
            report["video"] = {**bundle["video"],
                               "sha256": sha256_file(directory / bundle["video"]["file"])}
        write_json(report_path, report)
        print(f"Phase 9 engineering report: {report_path}")


if __name__ == "__main__":
    main()
