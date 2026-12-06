"""Run labeled contact and separation checks on a dedicated CARLA server."""

import argparse
from contextlib import ExitStack, nullcontext
import json
from pathlib import Path

from run_cp2_phase7 import FACTORY
from run_cp2_phase8_nominal import write_json
from src.execution.scenario_adapter import prepared_world
from src.oracle.geometry import surface_gap_m
from src.oracle.callback_drain import drain_collision_callbacks
from src.provenance.hashing import sha256_file
from src.recording.chase_video import ChaseVideo
from src.telemetry.multi_actor import ActorBinding, ActorRegistry
from src.telemetry.writer import make_run_dir


DT = 0.05
TICKS = 120


def judge(frames, callbacks, ids, expected_contact, *, first_tick=0, last_tick=TICKS, edge=None):
    """Require a bilateral contact event supported by the saved vehicle geometry."""
    gaps = {}
    world_frames = [row["world_frame"] for row in frames]
    trace_complete = (
        [row["relative_tick"] for row in frames] == list(range(first_tick, last_tick + 1))
        and all(b == a + 1 for a, b in zip(world_frames, world_frames[1:]))
        and all(not row["missing_required_roles"] for row in frames)
    )
    if trace_complete:
        for row in frames:
            ego, target = (row["actors"][role]["box_vertices_m"] for role in ("ego", "target"))
            gaps[row["world_frame"]] = surface_gap_m(ego, target)
    pair_frames = {}
    for role, other in (("ego", "target"), ("target", "ego")):
        pair_frames[role] = {
            event["frame"] for event in callbacks[role]
            if event["other_actor_id"] == ids[other] and event["impulse"] > 0
        }
    near = {frame for frame, gap in gaps.items() if gap is not None and gap <= 0.35}
    matched = sorted(pair_frames["ego"] & pair_frames["target"] & near)
    callbacks_in_window = all(event["frame"] in gaps for events in callbacks.values() for event in events)
    control_pass = bool(matched) if expected_contact else not near and not any(callbacks.values())
    edge_matched = None
    if edge is not None:
        edge_matched = bool(world_frames) and world_frames[0 if edge == "first" else -1] in matched
        control_pass = edge_matched
    return {
        "passed": trace_complete and callbacks_in_window and control_pass,
        "trace_complete": trace_complete,
        "callbacks_in_window": callbacks_in_window,
        "pair_callback_frames": {role: sorted(values) for role, values in pair_frames.items()},
        "bilateral_contact_frames": matched,
        **({"edge": edge, "edge_matched": edge_matched} if edge is not None else {}),
        "minimum_gap_m": min((gap for gap in gaps.values() if gap is not None), default=None),
    }


def run_fixture(client, route_data, directory, expected_contact, record_video, *, edge=None,
                horizon_ticks=TICKS):
    import carla
    from src.oracle.collision_sensor import CollisionSensor

    frames, cars, sensors = [], {}, {}
    # Predeclare the contact tick from the original three positive controls.
    first_tick, last_tick = {"first": (71, 78), "last": (63, 71)}.get(edge, (0, horizon_ticks))
    with prepared_world(client, "Town01", 42, dt=DT) as (world, setup), ExitStack() as stack:
        if setup["opendrive_sha256"] != route_data["opendrive_sha256"]:
            raise ValueError("saved route does not match the loaded Town01 map")
        carla_map = world.get_map()
        for role, index in (("ego", 0), ("target", 4 if expected_contact else 10)):
            point = route_data["waypoints"][index]
            waypoint = carla_map.get_waypoint_xodr(point["road_id"], point["lane_id"], point["s_m"])
            if waypoint is None or waypoint.is_junction:
                raise ValueError("fixture requires a resolved straight-lane waypoint")
            pose = waypoint.transform
            pose.location.z += 0.35
            blueprint = world.get_blueprint_library().find("vehicle.lincoln.mkz_2017")
            blueprint.set_attribute("role_name", role)
            actor = world.spawn_actor(blueprint, pose)
            cars[role] = actor
            stack.callback(actor.destroy)

        for actor in cars.values():
            actor.apply_control(carla.VehicleControl(brake=1.0))
        for _ in range(20):
            world.tick()
        for role, actor in cars.items():
            sensor = CollisionSensor(world, actor)
            sensors[role] = sensor
            stack.callback(sensor.stop)
            sensor.start()

        registry = ActorRegistry(ActorBinding(role, actor) for role, actor in cars.items())
        camera = ChaseVideo(world, cars["ego"], directory / "chase.mp4", DT) if record_video else nullcontext()
        with camera as video:
            for tick in range(last_tick + 1):
                world.tick()
                snapshot = world.get_snapshot()
                if tick >= first_tick:
                    frames.append(registry.capture(snapshot, tick))
                    if video and not frames[-1]["missing_required_roles"]:
                        video.update(snapshot.find(cars["ego"].id).get_transform())
                if tick == 0 and expected_contact:
                    cars["ego"].apply_control(carla.VehicleControl(throttle=0.38))
                if tick == 75:
                    cars["ego"].apply_control(carla.VehicleControl(brake=1.0))
            if video:
                video.finish(frames[-1]["world_frame"])
            drain_frames = drain_collision_callbacks(world, frames[-1]["world_frame"])
        for sensor in sensors.values():
            sensor.stop()
        raw_callbacks = {role: list(sensor.events) for role, sensor in sensors.items()}
        measured = {frame["world_frame"] for frame in frames}
        callbacks = ({role: [event for event in events if event["frame"] in measured]
                      for role, events in raw_callbacks.items()} if edge else raw_callbacks)
        ids = {role: actor.id for role, actor in cars.items()}

    evidence = directory / "collision_fixture_evidence.json"
    write_json(evidence, {"expected_contact": expected_contact, "setup": setup,
                          "frames": frames, "callbacks": callbacks, "actor_ids": ids,
                          "raw_callbacks": raw_callbacks, "drain_frames": drain_frames,
                          "measurement_window": {"first_tick": first_tick, "last_tick": last_tick, "edge": edge},
                          "video_frame_ids": video.frame_ids if video else []})
    return {**judge(frames, callbacks, ids, expected_contact, first_tick=first_tick,
                    last_tick=last_tick, edge=edge),
            "evidence_sha256": sha256_file(evidence),
            "video_sha256": sha256_file(directory / "chase.mp4") if video else None}


def main():
    import carla

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--route", type=Path, required=True)
    parser.add_argument("--output-root", type=Path,
                        default=FACTORY / "results/cp2/phase11/callback_validation",
                        help="Parent directory for a new timestamped control run.")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--horizon-ticks", type=int, default=TICKS)
    parser.add_argument("--contact-only", action="store_true", help="Run the labeled contact fixture only.")
    parser.add_argument("--record-video", action="store_true", help="Record the first run of each control.")
    parser.add_argument("--boundary-checks", action="store_true",
                        help="Test contact on first and last measured snapshots.")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeat count must be positive")
    if args.horizon_ticks < 1 or (args.boundary_checks and
                                 (args.horizon_ticks != TICKS or args.contact_only)):
        parser.error("use a positive horizon; boundary checks use their own fixed trial windows")
    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(30.0)
    if (client.get_client_version(), client.get_server_version()) != ("0.9.16", "0.9.16"):
        parser.error("CARLA client and server must both be 0.9.16")
    route = json.loads(args.route.read_text(encoding="utf-8"))
    _, output = make_run_dir(str(args.output_root))
    directory = Path(output)
    records = []
    labels = (("first", "last") if args.boundary_checks else
              ("contact",) if args.contact_only else ("separation", "contact"))
    for repeat in range(1, args.repeats + 1):
        for label in labels:
            run = directory / f"{label}_{repeat:02d}"
            run.mkdir()
            try:
                result = run_fixture(client, route, run, label != "separation",
                                     args.record_video and repeat == 1,
                                     edge=label if args.boundary_checks else None,
                                     horizon_ticks=args.horizon_ticks)
            except Exception as error:
                result = {"passed": False, "error": f"{type(error).__name__}: {error}"}
            row = {"fixture": label, "repeat": repeat, "directory": run.name, **result}
            records.append(row)
            write_json(run / "report.json", row)
    passed = all(row["passed"] for row in records)
    write_json(directory / "summary.json", {"passed": passed, "route_sha256": sha256_file(args.route),
                                           "runs": records})
    print(f"Collision control results: {directory / 'summary.json'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
