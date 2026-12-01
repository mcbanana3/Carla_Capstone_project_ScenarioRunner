"""Verify a closure-revision baseline and every bound replica offline."""
import json
from pathlib import Path

from src.experiments.baseline import verify_baseline_self_hash
from src.provenance.evidence import verify_sealed_run
from src.provenance.hashing import hash_run_folder
from src.replay.verifier import compare_traces, load_telemetry


def verify_baseline_folder(folder):
    folder = Path(folder)
    report = json.loads((folder / "baseline_report.json").read_text(encoding="utf-8"))
    reference = folder / "run_ref"
    manifest = json.loads((reference / "manifest.json").read_text(encoding="utf-8"))
    oracle = json.loads((reference / "oracle.json").read_text(encoding="utf-8"))
    checks = {"baseline_self_hash": verify_baseline_self_hash(report),
              "reference_integrity": all(verify_sealed_run(reference).values()),
              "reference_binding": report["reference_run"]["manifest_sha256"] == manifest["manifest_sha256"]
                  and report["reference_run"]["evidence"] == manifest["evidence"]
                  and report["config"] == manifest["config"],
              "nominal_oracle": oracle["verdict"] == "PASS"
                  and all(report["oracle"].get(k) == oracle.get(k)
                          for k in ("verdict", "category", "critical"))
                  and report["oracle"]["collision_count"] == oracle["collision"]["count"],
              "modules_complete": all(report["cp1_summary"].values())}
    ref = load_telemetry(str(reference / "telemetry.csv"))
    repro = report["reproducibility"]
    runs = repro.get("runs", [])
    ids = [r["run_id"] for r in runs]
    checks["replica_count"] = (len(runs) == repro["replicas"] > 0
                                and len(set(ids)) == len(ids))
    replica_checks, max_errors = [], []
    for run in runs:
        if Path(run["run_id"]).name != run["run_id"] or run["run_id"] in (".", ".."):
            replica_checks.append(False)
            continue
        path = folder / run["run_id"]
        inventory = json.loads((path / "hashes.json").read_text(encoding="utf-8"))
        required = {"telemetry.csv", "meta.json", "oracle_inputs.json", "verification.json"}
        computed = hash_run_folder(str(path), list(inventory))
        comparison = compare_traces(ref, load_telemetry(str(path / "telemetry.csv")),
                                    report["config"]["verification"], repro["warmup_ticks"])
        saved = json.loads((path / "verification.json").read_text(encoding="utf-8"))
        replica_checks.append(required <= inventory.keys() and computed == inventory == run["evidence"]
                              and comparison == saved == run["report"] and comparison["verdict"] == "PASS")
        if comparison.get("metrics"):
            max_errors.append(comparison["metrics"]["max_pos_err_m"])
    checks["replica_integrity_and_recomputation"] = bool(replica_checks) and all(replica_checks)
    checks["replica_summary"] = (repro["pass"] == len(runs) and bool(max_errors)
                                 and max(max_errors) == repro["worst_max_pos_err_m"])
    return checks
