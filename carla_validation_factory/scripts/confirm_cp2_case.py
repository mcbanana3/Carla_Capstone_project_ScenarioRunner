"""Repeat a saved CP2 engineering case with its original seed and recording policy."""

import argparse
from pathlib import Path
import subprocess
import sys

from run_cp2_campaign import read_json
from run_cp2_crossing import conflict_intervals
from run_cp2_phase7 import FACTORY
from run_cp2_phase8_nominal import write_json
from src.provenance.hashing import sha256_file
from src.replay.confirmation import compare_runs
from src.telemetry.writer import make_run_dir


def load_run(directory):
    for family, stem, evidence_name in (
        ("lead_brake", "lead_brake", "interaction_evidence.json"),
        ("crossing_traffic", "crossing", "crossing_evidence.json"),
    ):
        report_path = directory / f"{stem}_report.json"
        if report_path.is_file():
            break
    else:
        raise ValueError(f"no run report found in {directory}")
    report = read_json(report_path)
    path = directory / evidence_name
    if report["status"] != "ENGINEERING_RUN_COMPLETE" or sha256_file(path) != report["evidence_sha256"]:
        raise ValueError(f"run is incomplete or evidence hash differs in {directory}")
    evidence = read_json(path)
    artifacts = {report_path.name: sha256_file(report_path), path.name: report["evidence_sha256"]}
    if "video" in evidence:
        raw = evidence["video"]["file"]
        artifacts[raw] = report["video"]["sha256"] if family == "lead_brake" else report["video_sha256"]
        artifacts[report["overlay"]["file"]] = report["overlay"]["sha256"]
        if any(sha256_file(directory / name) != value for name, value in artifacts.items()):
            raise ValueError(f"recorded video hash differs in {directory}")
    return family, evidence, report, artifacts


def case_inputs(family, bundle, report):
    setup_fields = ("map", "opendrive_sha256", "fixed_delta_seconds", "max_substep_delta_time",
                    "max_substeps", "execution_seed", "seeds")
    keys = (("scenario", "scenario_id") if family == "lead_brake" else
            ("candidate_index", "variant", "junction_id", "survey_sha256", "conflict",
             "signal_policy", "crossing_release_tick", "route_waypoint_adjustments"))
    return {**{key: bundle[key] for key in keys},
            "setup": {key: bundle["setup"][key] for key in setup_fields},
            "controller_vehicle_source": bundle.get("controller_vehicle_source"),
            "route_sha256": report.get("route_sha256"),
            "planned_ticks": bundle["termination"]["planned_ticks"],
            "record_video": "video" in bundle}


def events(family, bundle):
    if family == "lead_brake":
        return {"lead_brake_trigger": bundle.get("trigger", {}).get("trigger_tick")}
    occupancy = conflict_intervals(bundle["frames"], bundle["conflict"], bundle["fixed_delta_seconds"])
    return {"crossing_release": bundle["crossing_release_tick"], **{
        f"{role}_{edge}": (ticks[index] if ticks else None)
        for role, values in occupancy.items() for ticks in [values["occupied_ticks"]]
        for edge, index in (("arrival", 0), ("last_occupied", -1))
    }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", type=Path, required=True, help="Directory containing the saved run report.")
    parser.add_argument("--carla-root", type=Path, required=True)
    geometry = parser.add_mutually_exclusive_group(required=True)
    geometry.add_argument("--route", type=Path)
    geometry.add_argument("--survey", type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--timeout-s", type=int, default=120)
    args = parser.parse_args()
    if args.repeats < 1 or args.timeout_s < 1:
        parser.error("repeats and timeout must be positive")
    family, reference, report, hashes = load_run(args.source_run)
    identity = case_inputs(family, reference, report)
    if family == "lead_brake":
        if not args.route or sha256_file(args.route) != identity["route_sha256"]:
            parser.error("provide the original lead-braking route JSON")
    elif not args.survey or sha256_file(args.survey) != identity["survey_sha256"]:
        parser.error("provide the original crossing survey JSON")

    import carla

    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(5)
    if (client.get_client_version(), client.get_server_version()) != ("0.9.16", "0.9.16"):
        parser.error("CARLA client and server must both be 0.9.16")
    _, path = make_run_dir(str(FACTORY / "results/cp2/phase12"))
    output = Path(path)
    scripts = Path(__file__).resolve().parent
    manifest = {"family": family, "source_run": str(args.source_run.resolve()),
                "source_sha256": hashes, "case": identity, "requested_repeats": args.repeats,
                "repetitions": []}
    summary = output / "confirmation.json"
    if family == "lead_brake":
        scenario = output / "scenario.json"
        write_json(scenario, identity["scenario"])
        command = ["run_cp2_lead_brake.py", "--route", str(args.route), "--scenario", str(scenario)]
        if identity["record_video"]:
            command.append("--record-video")
    else:
        command = ["run_cp2_crossing.py", "--survey", str(args.survey),
                   "--candidate-index", str(identity["candidate_index"]), "--variant", identity["variant"],
                   "--execution-seed", str(identity["setup"]["execution_seed"])]
        if not identity["record_video"]:
            command.append("--no-video")
    manifest["rerun_runner_sha256"] = sha256_file(scripts / command[0])
    write_json(summary, manifest)
    print(f"Confirmation report: {summary}", flush=True)
    for repeat in range(1, args.repeats + 1):
        directory = output / f"repeat_{repeat:02d}"
        log = directory.with_suffix(".log")
        row = {"repeat": repeat, "run": directory.name, "worker_log": log.name}
        try:
            with log.open("wb") as stream:
                subprocess.run([sys.executable, str(scripts / command[0]), *command[1:],
                                "--carla-root", str(args.carla_root), "--output-dir", str(directory)],
                               stdout=stream, stderr=subprocess.STDOUT, timeout=args.timeout_s, check=True)
            rerun_family, candidate, candidate_report, candidate_hashes = load_run(directory)
            if rerun_family != family or case_inputs(family, candidate, candidate_report) != identity:
                raise ValueError("rerun inputs or environment differ from the saved case")
            row.update(artifacts_sha256=candidate_hashes, **compare_runs(
                reference, candidate, family, reference_events=events(family, reference),
                candidate_events=events(family, candidate),
            ))
        except (OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
            row.update(strict_trace="UNRESOLVED", fixture_events="UNRESOLVED",
                       collision_mechanism="UNRESOLVED", error=str(error))
        manifest["repetitions"].append(row)
        write_json(summary, manifest)
        print(f"Repeat {repeat}: {row['strict_trace']}", flush=True)
    return int(any(row["strict_trace"] in ("INVALID", "UNRESOLVED") for row in manifest["repetitions"]))


if __name__ == "__main__":
    raise SystemExit(main())
