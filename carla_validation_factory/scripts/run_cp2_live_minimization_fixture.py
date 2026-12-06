"""Reduce the measured horizon of a labeled live CARLA contact fixture."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from run_cp2_phase7 import FACTORY
from run_cp2_phase8_nominal import write_json
from validate_cp2_collision_callbacks import TICKS, judge
from src.minimization.reducer import minimize, verify_bundle
from src.provenance.hashing import sha256_file
from src.telemetry.writer import make_run_dir


TARGET = {"family": "lead_brake", "category": "collision",
          "roles": ["ego", "target"], "mechanism": "same-lane rear contact"}
BUFFER = 8
SCRIPTS = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def observe(directory, row, horizon):
    evidence_path = directory / "collision_fixture_evidence.json"
    evidence_hash = sha256_file(evidence_path)
    if evidence_hash != row.get("evidence_sha256"):
        raise ValueError("collision evidence hash mismatch")
    evidence = read(evidence_path)
    if (evidence["measurement_window"] != {"first_tick": 0, "last_tick": horizon, "edge": None}
            or evidence["expected_contact"] is not True):
        raise ValueError("measurement or contact policy differs")
    frames = evidence["frames"]
    end = frames[-1]["world_frame"]
    if evidence["drain_frames"] != list(range(end + 1, end + 9)):
        raise ValueError("callback drain window differs")
    result = judge(frames, evidence["callbacks"], evidence["actor_ids"], True, last_tick=horizon)
    if any(row.get(key) != value for key, value in result.items()):
        raise ValueError("recorded contact result differs from rejudgment")
    contact_frames = set(result["bilateral_contact_frames"])
    ticks = [frame["relative_tick"] for frame in frames if frame["world_frame"] in contact_frames]
    video_hash = row.get("video_sha256")
    if video_hash and sha256_file(directory / "chase.mp4") != video_hash:
        raise ValueError("chase video hash mismatch")
    return {"evidence_status": "COMPLETE" if result["passed"] else "UNRESOLVED",
            "events": [{"signature": TARGET, "tick": ticks[-1]}] if ticks else [],
            "contact_ticks": ticks, "evidence_path": str(evidence_path.resolve()),
            "evidence_sha256": evidence_hash, "video_sha256": video_hash,
            "opendrive_sha256": evidence["setup"]["opendrive_sha256"]}


def run(source_path, route, output):
    source_summary = read(source_path)
    route_hash = sha256_file(route)
    if source_summary["route_sha256"] != route_hash:
        raise ValueError("route hash differs from the source fixture")
    contacts = [row for row in source_summary["runs"] if row["fixture"] == "contact"]
    if [row["repeat"] for row in contacts] != [1, 2, 3, 4, 5]:
        raise ValueError("source must contain five ordered live contact trials")
    observations = [observe(source_path.parent / row["directory"], row, TICKS) for row in contacts]
    ticks = observations[0]["contact_ticks"]
    map_hash = observations[0]["opendrive_sha256"]
    if not ticks or any(row["contact_ticks"] != ticks or row["opendrive_sha256"] != map_hash
                        for row in observations):
        raise ValueError("source contact timing or map differs across trials")
    floor = ticks[-1] + BUFFER
    source = {"family": "lead_brake", "required_actors": ["ego", "target"],
              "optional_actors": [], "optional_events": [], "parameters": {},
              "execution_seed": 42, "horizon_ticks": TICKS, "route_sha256": route_hash,
              "source_summary_sha256": sha256_file(source_path)}
    call_number = 0

    def execute(candidate, remaining):
        nonlocal call_number
        call_number += 1
        call = output / f"call_{call_number:02d}"
        call.mkdir()
        horizon = candidate["horizon_ticks"]
        print(f"Live call {call_number}: horizon {horizon}", flush=True)
        with (call / "worker.log").open("wb") as log:
            try:
                subprocess.run([sys.executable, str(SCRIPTS / "validate_cp2_collision_callbacks.py"),
                                "--route", str(route), "--output-root", str(call),
                                "--horizon-ticks", str(horizon), "--repeats", "1",
                                "--contact-only", "--record-video"],
                               stdout=log, stderr=subprocess.STDOUT, timeout=remaining, check=False)
            except subprocess.TimeoutExpired as error:
                raise TimeoutError(f"CARLA worker exceeded the remaining budget: {call}") from error
        try:
            summary_path, = call.glob("*/summary.json")
            summary = read(summary_path)
            row, = summary["runs"]
            trial = summary_path.parent / row["directory"]
            if summary["route_sha256"] != route_hash or not row.get("trace_complete"):
                raise ValueError(row.get("error") or "live trace or route was invalid")
            observation = observe(trial, row, horizon)
            if observation["opendrive_sha256"] != map_hash:
                raise ValueError("live map differs from the source fixture")
            observation["exact_source_contact_ticks"] = observation["contact_ticks"] == ticks
            return observation
        except (OSError, ValueError, KeyError) as error:
            return {"evidence_status": "UNRESOLVED", "reason": str(error),
                    "worker_log": str((call / "worker.log").resolve())}

    bundle = minimize(source, TARGET, observations, execute,
                      lambda case: floor <= case["horizon_ticks"] <= TICKS,
                      domains={}, buffer_ticks=BUFFER, minimum_horizon=floor,
                      call_budget=20, wall_seconds=300)
    path = output / "live_fixture_minimization.json"
    write_json(path, bundle)
    verify_bundle(read(path))
    print(f"{bundle['status']}: {len(bundle['calls'])} live CARLA calls")
    print(f"Bundle: {path}")
    return int(bundle["status"] == "UNRESOLVED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-summary", type=Path, required=True)
    parser.add_argument("--route", type=Path, required=True)
    args = parser.parse_args()
    _, output = make_run_dir(str(FACTORY / "results/cp2/phase13/live_minimization_fixture"))
    return run(args.source_summary, args.route, Path(output))


if __name__ == "__main__":
    raise SystemExit(main())
