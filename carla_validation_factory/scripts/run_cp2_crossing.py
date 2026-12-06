"""Run a filmed Town01 crossing engineering fixture with frame-aligned metrics."""

import argparse
from contextlib import ExitStack
from dataclasses import asdict
import json
import math
from pathlib import Path
import sys
import traceback
from types import SimpleNamespace

from run_cp2_phase7 import FACTORY, REPO, RPC_TIMEOUT_SECONDS, git
from run_cp2_phase8_nominal import write_json
from build_cp2_coverage_demo import panel
from src.controllers.basic_agent import build_agent
from src.controllers.snapshot_vehicles import SnapshotFleet
from src.execution.lifecycle import RunStatus, Termination
from src.execution.scenario_adapter import prepared_world
from src.oracle.geometry import surface_gap_m
from src.oracle.callback_drain import drain_collision_callbacks
from src.oracle.multi_actor import assess_interactions
from src.provenance.hashing import sha256_file
from src.recording.chase_video import ChaseVideo
from src.scenarios.crossing_survey import resolve_survey_waypoints
from src.telemetry.multi_actor import ActorBinding, ActorRegistry
from src.telemetry.writer import make_run_dir


def conflict_intervals(frames, conflict, dt):
    """Measure when each actor's projected footprint enters the surveyed conflict zone."""
    from shapely.geometry import MultiPoint, Point

    point = Point(conflict["x_m"], conflict["y_m"])
    radius = conflict.get("zone_radius_m", 0.0)
    result = {}
    for role in ("ego", "crossing_0"):
        ticks = []
        for row in frames:
            actor = row["actors"][role]
            if actor["present"] and MultiPoint(
                [(x, y) for x, y, _ in actor["box_vertices_m"]]
            ).convex_hull.distance(point) <= radius:
                ticks.append(row["relative_tick"])
        result[role] = {
            "first_occupancy_s": ticks[0] * dt if ticks else None,
            "last_occupancy_s": ticks[-1] * dt if ticks else None,
            "occupied_ticks": ticks,
        }
    return result


def conflict_zone(candidate):
    """Set the pilot zone radius to half the narrower lane at the conflict."""
    center = candidate["conflict"]
    nearest = [
        min(candidate[key], key=lambda wp: math.hypot(wp["x_m"] - center["x_m"],
                                                     wp["y_m"] - center["y_m"]))
        for key in ("ego_route", "crossing_route")
    ]
    radius = min(wp["lane_width_m"] for wp in nearest) / 2.0
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("invalid surveyed lane widths at conflict")
    return {**center, "zone_radius_m": radius}


def render_overlay(directory, bundle, report):
    import cv2

    video = bundle["video"]
    frames = {row["world_frame"]: row for row in bundle["frames"]}
    width, height = video["resolution"]
    source = directory / video["file"]
    output = directory / "chase_metrics.mp4"
    reader = cv2.VideoCapture(str(source))
    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), video["fps"], (width, height))
    matched = 0
    try:
        if not reader.isOpened() or not writer.isOpened():
            raise RuntimeError("could not open crossing chase video")
        for frame_id in video["world_frame_ids"]:
            ok, image = reader.read()
            if not ok:
                raise RuntimeError("crossing video ended before its frame index")
            row = frames.get(frame_id)
            state = ["Awaiting measurement"]
            clock = f"World frame {frame_id}"
            if row is not None:
                matched += 1
                ego, crossing = (row["actors"][role] for role in ("ego", "crossing_0"))
                gap = surface_gap_m(ego["box_vertices_m"], crossing["box_vertices_m"])
                tick = row["relative_tick"]
                clock = f"Frame {frame_id} | {tick * bundle['fixed_delta_seconds']:.2f} s"
                state = [f"Ego {math.hypot(*ego['velocity_mps']):.2f} m/s",
                         f"Crossing {math.hypot(*crossing['velocity_mps']):.2f} m/s",
                         f"Surface gap {gap:.2f} m" if gap is not None else "Surface gap N/A"]
                first_control, second_control = ego["applied_control"], crossing["applied_control"]
                if first_control is not None and second_control is not None:
                    state.append(f"Brake ego {first_control['brake']:.2f} | cross {second_control['brake']:.2f}")
            panel(image, 14, 14, 322, f"TOWN01 | CROSSING | {bundle['variant'].upper()}", [
                clock, f"Junction {bundle['junction_id']}", "Ego: nearest car | BasicAgent",
                "Crossing car: separate approach", "ScenarioRunner advances the world",
            ])
            panel(image, width - 288, 14, 274, "LIVE VEHICLE STATE", state)
            def arrival(role):
                value = report["conflict_occupancy"][role]["first_occupancy_s"]
                return f"{value:.2f} s" if value is not None else "not observed"

            gap = report["observations"]["minimum_pair_gaps"][0]["minimum_gap_m"]
            zone_radius = bundle["conflict"].get("zone_radius_m", 0.0)
            panel(image, 14, height - 151, 358, f"CONFLICT ZONE | RADIUS {zone_radius:.2f} m", [
                f"Ego arrival {arrival('ego')}", f"Crossing arrival {arrival('crossing_0')}",
                f"Minimum footprint gap {gap:.2f} m",
                f"Collision episodes {len(report['observations']['collision_episodes'])}",
                f"Evidence {report['observations']['evidence_status']}",
            ])
            writer.write(image)
        if reader.read()[0] or not matched:
            raise RuntimeError("camera frames do not match the saved frame index")
    finally:
        reader.release()
        writer.release()
    return {"file": output.name, "sha256": sha256_file(output), "matched_measurement_frames": matched}


def run_crossing(client, world, candidate, directory, bundle, *, record_video=True):
    import carla
    import py_trees
    from src.oracle.collision_sensor import CollisionSensor
    from srunner.scenariomanager.carla_data_provider import CarlaDataProvider
    from srunner.scenariomanager.scenario_manager import ScenarioManager

    dt = bundle["fixed_delta_seconds"]
    horizon = 360
    carla_map = world.get_map()
    cars, sensors = {}, {}
    video = None
    frames = bundle["frames"]
    manager = None
    bundle["route_waypoint_adjustments"] = {}
    try:
        with ExitStack() as resources:
            route_plans = {}
            for role, key, speed in (("ego", "ego_route", 8.0), ("crossing_0", "crossing_route", 8.0)):
                def project(point):
                    return carla_map.get_waypoint(
                        carla.Location(x=point["x_m"], y=point["y_m"], z=point["z_m"]),
                        project_to_road=True, lane_type=carla.LaneType.Driving,
                    )

                try:
                    route, adjustments = resolve_survey_waypoints(carla_map, candidate[key], project=project)
                except ValueError as exc:
                    raise ValueError(f"could not resolve {key}: {exc}") from exc
                if not route:
                    raise ValueError(f"surveyed {key} is empty")
                bundle["route_waypoint_adjustments"][key] = adjustments
                blueprint = world.get_blueprint_library().find("vehicle.lincoln.mkz_2017")
                blueprint.set_attribute("role_name", role)
                spawn = route[0].transform
                spawn.location.z += 0.35
                actor = world.spawn_actor(blueprint, spawn)
                cars[role] = actor
                resources.callback(actor.destroy)
                sensor = CollisionSensor(world, actor)
                sensors[role] = sensor
                resources.callback(sensor.stop)
                sensor.start()
                route_plans[role] = (route, speed)
            fleet = SnapshotFleet(carla_map, cars)
            agents = {}
            for role, (route, speed) in route_plans.items():
                agent = build_agent(fleet.vehicles[role], route, speed, dt)
                agent.ignore_traffic_lights(True)
                agents[role] = agent
            registry = ActorRegistry(ActorBinding(role, actor) for role, actor in fleet.vehicles.items())
            if record_video:
                video = resources.enter_context(ChaseVideo(world, cars["ego"], directory / "chase.mp4", dt))
            release_tick = 80 if bundle["variant"] == "nominal" else 0
            bundle["crossing_release_tick"] = release_tick

            class Drive(py_trees.behaviour.Behaviour):
                def __init__(self):
                    super().__init__("Town01 crossing")
                    self.relative_tick = 0
                    self.spawn_wait = 0
                    self.controls = {}

                def update(self):
                    snapshot = world.get_snapshot()
                    frame = registry.capture(snapshot, self.relative_tick, applied_controls=self.controls)
                    if frame["missing_required_roles"]:
                        if not frames and self.spawn_wait < 10:
                            self.spawn_wait += 1
                            return py_trees.common.Status.RUNNING
                        raise RuntimeError("required actor missing from a crossing snapshot")
                    frames.append(frame)
                    fleet.set_snapshot(snapshot)
                    if video is not None:
                        video.update(snapshot.find(cars["ego"].id).get_transform())
                    if self.relative_tick == horizon:
                        return py_trees.common.Status.SUCCESS
                    controls = {}
                    for role, agent in agents.items():
                        control = (carla.VehicleControl(brake=1.0)
                                   if role == "crossing_0" and self.relative_tick < release_tick
                                   else agent.run_step())
                        fleet.vehicles[role].apply_control(control)
                        controls[role] = {"throttle": control.throttle, "steer": control.steer, "brake": control.brake}
                    self.controls = controls
                    self.relative_tick += 1
                    return py_trees.common.Status.RUNNING

            drive = Drive()
            CarlaDataProvider.set_client(client)
            CarlaDataProvider.set_world(world)
            manager = ScenarioManager(sync_mode=True, timeout=RPC_TIMEOUT_SECONDS + 5)
            try:
                manager.load_scenario(SimpleNamespace(
                    scenario_tree=drive, ego_vehicles=[cars["ego"]], other_actors=[cars["crossing_0"]],
                    terminate=lambda: None,
                ))
                manager.run_scenario()
            except BaseException:
                manager.stop_scenario()
                manager.cleanup()
                raise
            if drive.status != py_trees.common.Status.SUCCESS or len(frames) != horizon + 1:
                raise RuntimeError("crossing fixture did not reach its planned horizon")
            if video is not None:
                video.finish(frames[-1]["world_frame"])
            bundle["collision_drain_frames"] = drain_collision_callbacks(world, frames[-1]["world_frame"])
            bundle["termination"] = asdict(Termination(
                RunStatus.COMPLETED_HORIZON, horizon, horizon, "planned horizon reached", "SUCCESS", False,
            ))
    finally:
        measured = {row["world_frame"] for row in frames}
        roles_by_id = {actor.id: role for role, actor in cars.items()}
        bundle["raw_collision_callbacks"] = [
            {**event, "actor": role, "world_frame": event["frame"],
             "other_actor": roles_by_id.get(event["other_actor_id"], f"external:{event['other_actor_id']}")}
            for role, sensor in sensors.items() for event in sensor.events
        ]
        bundle["collision_callbacks"] = [
            event for event in bundle["raw_collision_callbacks"] if event["world_frame"] in measured
        ]
        if video is not None and video.frame_ids:
            bundle["video"] = {"file": "chase.mp4", "fps": 1 / dt,
                               "resolution": [video.width, video.height], "world_frame_ids": video.frame_ids}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carla-root", required=True, type=Path)
    parser.add_argument("--survey", required=True, type=Path)
    parser.add_argument("--candidate-index", type=int, default=1, help="Zero-based surveyed candidate")
    parser.add_argument("--variant", choices=("nominal", "tight"), default="nominal")
    parser.add_argument("--execution-seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, help="New directory for this run's artifacts")
    parser.add_argument("--no-video", action="store_true")
    args = parser.parse_args()
    survey = json.loads(args.survey.read_text(encoding="utf-8"))
    if not 0 <= args.candidate_index < len(survey["candidates"]):
        parser.error("candidate index is outside the saved survey")
    candidate = survey["candidates"][args.candidate_index]
    sys.path[:0] = [str(REPO / "scenario_runner"),
                   str(args.carla_root.resolve() / "PythonAPI" / "carla")]
    if args.output_dir:
        directory = args.output_dir
        directory.mkdir(parents=True, exist_ok=False)
    else:
        _, folder = make_run_dir(str(FACTORY / "results/cp2/phase10"))
        directory = Path(folder)
    bundle = {
        "schema": "carla_validation_factory/crossing_engineering/v1", "variant": args.variant,
        "candidate_index": args.candidate_index, "junction_id": candidate["junction_id"],
        "survey_sha256": sha256_file(args.survey), "conflict": conflict_zone(candidate),
        "fixed_delta_seconds": 0.05, "frames": [],
        "signal_policy": "Both scripted agents ignore traffic lights for the controlled fixture",
        "controller_vehicle_source": "Same-tick snapshots and cached bounding boxes for the closed fixture fleet",
    }
    report = {"status": "FAIL", "commit": git("rev-parse", "HEAD"), "variant": args.variant}
    try:
        import carla

        client = carla.Client("127.0.0.1", 2000)
        client.set_timeout(RPC_TIMEOUT_SECONDS)
        if (client.get_client_version(), client.get_server_version()) != ("0.9.16", "0.9.16"):
            raise RuntimeError("expected CARLA client and server 0.9.16")
        with prepared_world(client, "Town01", args.execution_seed) as (world, setup):
            if setup["opendrive_sha256"] != survey["setup"]["opendrive_sha256"]:
                raise RuntimeError("live map differs from crossing survey")
            bundle["setup"] = setup
            run_crossing(client, world, candidate, directory, bundle, record_video=not args.no_video)
        observations = assess_interactions(bundle["frames"], bundle["collision_callbacks"],
                                           Termination(**bundle["termination"]), fixed_delta_seconds=0.05)
        if observations["evidence_status"] == "INVALID" or not observations["minimum_pair_gaps"]:
            raise RuntimeError("crossing measurement evidence is invalid")
        report["observations"] = observations
        occupancy = conflict_intervals(bundle["frames"], bundle["conflict"], 0.05)
        report["conflict_occupancy"] = occupancy
        ego_arrival, crossing_arrival = (occupancy[role]["first_occupancy_s"] for role in ("ego", "crossing_0"))
        report["both_actors_reached_conflict"] = ego_arrival is not None and crossing_arrival is not None
        report["arrival_offset_s"] = (
            crossing_arrival - ego_arrival if report["both_actors_reached_conflict"] else None
        )
        report["overlapping_conflict_ticks"] = sorted(
            set(occupancy["ego"]["occupied_ticks"]) & set(occupancy["crossing_0"]["occupied_ticks"])
        )
        if not args.no_video:
            report["overlay"] = render_overlay(directory, bundle, report)
            report["video_sha256"] = sha256_file(directory / "chase.mp4")
            print(f"Annotated crossing video: {directory / 'chase_metrics.mp4'}")
        report["status"] = "ENGINEERING_RUN_COMPLETE"
    except (Exception, KeyboardInterrupt):
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        evidence = directory / "crossing_evidence.json"
        write_json(evidence, bundle)
        report["evidence_sha256"] = sha256_file(evidence)
        write_json(directory / "crossing_report.json", report)
        print(f"Crossing report: {directory / 'crossing_report.json'}")


if __name__ == "__main__":
    main()
