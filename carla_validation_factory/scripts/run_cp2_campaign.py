"""Run a resumable Phase 11 engineering campaign on a dedicated local CARLA server."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from run_cp2_lead_brake import fixture_spec
from run_cp2_crossing import conflict_intervals
from run_cp2_phase8_nominal import write_json
from src.coverage.campaign import coverage_policy, extract
from src.execution.lifecycle import RunStatus
from src.experiments.campaign import AttemptResult, CampaignLedger, CampaignSpec
from src.generation.search import Proposal, resolve_lead_brake
from src.provenance.hashing import sha256_file
from src.scenarios.spec import case_id


SCRIPTS = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run_attempt(args, template, proposal, call):
    folder = args.output / f"call_{call['call_id']:04d}"
    evidence_folder = folder / "run"
    folder.mkdir()
    params = proposal["parameters"]
    video = proposal["ordinal"] < 2
    common = ["--carla-root", str(args.carla_root), "--output-dir", str(evidence_folder)]
    if proposal["family"] == "lead_brake":
        scenario = resolve_lead_brake(
            Proposal(**{key: proposal[key] for key in Proposal.__dataclass_fields__}), template,
        )
        spec_file = folder / "scenario.json"
        write_json(spec_file, scenario)
        command = ["run_cp2_lead_brake.py", "--route", str(args.route), "--scenario", str(spec_file)]
        if video:
            command.append("--record-video")
        report_name, evidence_name = "lead_brake_report.json", "interaction_evidence.json"
    else:
        command = ["run_cp2_crossing.py", "--survey", str(args.survey),
                   "--candidate-index", str(params["candidate_index"]), "--variant", params["variant"],
                   "--execution-seed", str(proposal["execution_seed"])]
        if not video:
            command.append("--no-video")
        report_name, evidence_name = "crossing_report.json", "crossing_evidence.json"

    def storage_bytes():
        return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())

    with (folder / "worker.log").open("wb") as log:
        try:
            worker = subprocess.run([sys.executable, str(SCRIPTS / command[0]), *command[1:], *common],
                                    stdout=log, stderr=subprocess.STDOUT, timeout=call["timeout_s"])
        except subprocess.TimeoutExpired:
            return AttemptResult(RunStatus.TIMEOUT, "worker killed at the call deadline",
                                 storage_bytes=storage_bytes(), artifact_path=str(folder))
    report_path = evidence_folder / report_name
    evidence_path = evidence_folder / evidence_name
    if not report_path.is_file() or not evidence_path.is_file():
        return AttemptResult(RunStatus.SERVER_ERROR, f"worker exited {worker.returncode} before sealing evidence",
                             storage_bytes=storage_bytes(), artifact_path=str(folder))
    report, evidence = read_json(report_path), read_json(evidence_path)
    digest_value = sha256_file(evidence_path)
    termination = evidence.get("termination", {})
    ticks = termination.get("terminal_tick")
    if digest_value != report.get("evidence_sha256"):
        return AttemptResult(RunStatus.SENSOR_ERROR, "saved evidence digest differs from the report",
                             ticks=ticks, storage_bytes=storage_bytes(), artifact_path=str(folder))
    if worker.returncode or report["status"] != "ENGINEERING_RUN_COMPLETE":
        status = termination.get("status")
        failures = {RunStatus.SPAWN_ERROR, RunStatus.SERVER_ERROR, RunStatus.SENSOR_ERROR,
                    RunStatus.TIMEOUT, RunStatus.INVALID_SPEC}
        return AttemptResult(RunStatus(status) if status in failures else RunStatus.SERVER_ERROR,
                             termination.get("reason") or f"worker exited {worker.returncode}; see worker.log",
                             ticks=ticks, storage_bytes=storage_bytes(), artifact_path=str(evidence_path),
                             evidence_sha256=digest_value)
    occupancy = None
    if proposal["family"] == "crossing_traffic":
        occupancy = conflict_intervals(evidence["frames"], evidence["conflict"],
                                       evidence["fixed_delta_seconds"])
    status, inputs, behaviors, signature = extract(
        evidence, occupancy, proposal["family"], candidates=args.crossing_candidate,
    )
    if status == "INVALID" or status != report["observations"]["evidence_status"]:
        return AttemptResult(RunStatus.SENSOR_ERROR, "saved evidence failed offline reassessment",
                             ticks=ticks, storage_bytes=storage_bytes(), artifact_path=str(evidence_path),
                             evidence_sha256=digest_value)
    return AttemptResult(RunStatus.COMPLETED_HORIZON, f"engineering horizon complete; evidence {status.lower()}",
                         ticks=ticks, storage_bytes=storage_bytes(), artifact_path=str(evidence_path),
                         evidence_sha256=digest_value, evidence_complete=status == "COMPLETE",
                         input_cells=inputs, behavior_cells=behaviors, failure_signature=signature)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("carla-root", "route", "survey", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--master-seed", type=int, required=True)
    parser.add_argument("--method", choices=("random", "guided"), required=True)
    parser.add_argument("--crossing-candidate", type=int, action="append", required=True)
    parser.add_argument("--slots", type=int, default=10)
    parser.add_argument("--retry-budget", type=int, default=1)
    parser.add_argument("--timeout-s", type=float, default=120)
    parser.add_argument("--wall-budget-s", type=float, default=1800)
    parser.add_argument("--recover-interrupted", action="store_true",
                        help="Use only after confirming that the previous worker has exited.")
    args = parser.parse_args()
    candidates = read_json(args.survey)["candidates"]
    if any(not 0 <= index < len(candidates) for index in args.crossing_candidate):
        parser.error("crossing candidate index is outside the survey")
    if not (args.carla_root / "PythonAPI" / "carla" / "agents").is_dir():
        parser.error("CARLA root must contain PythonAPI/carla/agents")

    template = fixture_spec("nominal")
    template["simulation"]["horizon_ticks"] = 360
    route_hash, survey_hash = sha256_file(args.route), sha256_file(args.survey)
    policy_hash = digest({
        "recording": "first proposal for each family",
        "coverage": coverage_policy(args.crossing_candidate),
        "template": template,
        "runner_files": {name: sha256_file(SCRIPTS / name) for name in (
            "run_cp2_campaign.py", "run_cp2_lead_brake.py", "run_cp2_crossing.py")},
    })
    spec = CampaignSpec(args.master_seed, args.method, tuple(args.crossing_candidate), args.slots,
                        args.retry_budget, args.timeout_s, args.wall_budget_s,
                        digest([route_hash, survey_hash, policy_hash]))

    def identify(proposal):
        if proposal.family == "lead_brake":
            return case_id(resolve_lead_brake(proposal, template), route_hash, policy_hash)
        return digest([proposal.family, proposal.parameters, proposal.execution_seed, survey_hash, policy_hash])

    # Preflight before committing a slot or consuming a worker call.
    import carla

    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(min(args.timeout_s, 5))
    try:
        versions = client.get_client_version(), client.get_server_version()
    except RuntimeError as error:
        parser.exit(1, f"CARLA preflight failed: {error}\n")
    if versions != ("0.9.16", "0.9.16"):
        parser.exit(1, f"Expected CARLA client and server 0.9.16; got {versions}\n")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    with CampaignLedger(args.output / "campaign.sqlite", spec) as ledger:
        summary = ledger.run(identify, lambda proposal, call: run_attempt(args, template, proposal, call),
                             recover_interrupted=args.recover_interrupted)
    summary["protocol_id"] = spec.protocol_id
    summary["annotated_videos"] = [
        {"path": video.relative_to(args.output).as_posix(), "sha256": sha256_file(video)}
        for video in sorted(args.output.glob("call_*/run/chase_metrics.mp4"))
    ]
    write_json(args.output / "summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
