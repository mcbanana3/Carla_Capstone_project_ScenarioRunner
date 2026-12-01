"""Phase 6: run the full CP1 pipeline and emit a consolidated baseline report."""
from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timezone

import yaml

sys.path.insert(0, os.path.abspath(os.path.dirname(os.path.dirname(__file__))))

from src.execution.executor import DeterministicExecutor           # noqa: E402
from src.telemetry.writer import (                                 # noqa: E402
    make_run_dir, write_telemetry, write_meta,
)
from src.provenance.hashing import hash_run_folder, write_hashes   # noqa: E402
from src.replay.verifier import (                                  # noqa: E402
    compare_traces, load_telemetry, write_verification,
)
from src.provenance.evidence import save_oracle_inputs, seal_run, verify_sealed_run
from src.experiments.baseline import (                             # noqa: E402
    assemble_baseline, write_baseline, verify_baseline_self_hash, summarize,
)

REPO_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
SR_DIR = os.path.abspath(os.path.join(REPO_DIR, "..", "scenario_runner"))


def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _exec(cfg, run_id, record=False, data_root="data"):
    """Execute once; returns (run_path, executor, rows)."""
    _, run_path = make_run_dir(data_root, run_id)
    rec_path = None
    if record:
        rec_path = os.path.abspath(os.path.join(
            run_path, cfg.get("recording", {}).get("filename", "recording.log")))
    ex = DeterministicExecutor(cfg, recorder_log_path=rec_path)
    ex.connect()
    rows = ex.run()
    write_telemetry(run_path, rows)
    write_meta(run_path, {
        "run_id": run_id, "config": cfg,
        "server_version": ex.client.get_server_version(),
        "client_version": ex.client.get_client_version(),
        "n_ticks": len(rows),
    })
    save_oracle_inputs(run_path, ex.collision_events, ex.distances_to_road)
    return run_path, ex, rows


def main() -> int:
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config/baseline_config.yaml"
    cfg = load_config(cfg_path)
    replicas = int(cfg.get("baseline", {}).get("reproducibility_replicas", 3))
    tol = cfg["verification"]
    warmup = int(tol.get("warmup_ticks", 0))
    if replicas < 1:
        raise ValueError("baseline requires at least one replica")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    baseline_id = f"baseline_{stamp}"
    baseline_dir = os.path.join(cfg["output"]["data_dir"], baseline_id)
    os.makedirs(baseline_dir, exist_ok=True)

    # ---- 1) reference run (with recording) ----
    print("[baseline] executing reference run ...")
    ref_path, ref_ex, ref_rows = _exec(
        cfg, os.path.join(baseline_id, "run_ref"),
        record=True, data_root=cfg["output"]["data_dir"])
    time.sleep(1.0)

    manifest, oracle_report = seal_run(
        ref_path, cfg, ref_ex.client.get_server_version(),
        ref_ex.client.get_client_version(), REPO_DIR,
        SR_DIR if os.path.isdir(SR_DIR) else None)
    evidence_checks = verify_sealed_run(ref_path)
    if not all(evidence_checks.values()):
        raise ValueError(f"reference evidence verification failed: {evidence_checks}")

    # ---- 2) reproducibility replicas ----
    print(f"[baseline] executing {replicas} reproducibility replicas ...")
    ref_csv = os.path.join(ref_path, "telemetry.csv")
    ref_trace = load_telemetry(ref_csv)
    n_pass, worst = 0, 0.0
    replica_reports = []
    for i in range(1, replicas + 1):
        rp, _, _ = _exec(cfg, os.path.join(baseline_id, f"run_v{i}"),
                         record=False, data_root=cfg["output"]["data_dir"])
        cand = load_telemetry(os.path.join(rp, "telemetry.csv"))
        rep = compare_traces(ref_trace, cand, tol, warmup=warmup)
        write_verification(rp, rep)
        replica_hashes = hash_run_folder(rp, ["telemetry.csv", "meta.json", "oracle_inputs.json", "verification.json"])
        write_hashes(rp, replica_hashes)
        replica_reports.append({"run_id": os.path.basename(rp), "report": rep,
                                "evidence": replica_hashes})
        if not rep.get("valid"):
            raise ValueError(f"invalid replica: {rep}")
        if rep["verdict"] == "PASS":
            n_pass += 1
        worst = max(worst, rep["metrics"]["max_pos_err_m"])
        print(f"   replica {i}: {rep['verdict']} "
              f"(max_pos_err={rep['metrics']['max_pos_err_m']} m)")

    reproducibility = {
        "evaluated": True,
        "replicas": replicas,
        "pass": n_pass,
        "worst_max_pos_err_m": round(worst, 4),
        "tolerances": tol,
        "warmup_ticks": warmup,
        "runs": replica_reports,
    }

    # ---- 3) consolidated baseline report ----
    report = assemble_baseline(baseline_id, cfg, manifest,
                               oracle_report, reproducibility, evidence_checks)
    report_path = write_baseline(baseline_dir, report)

    print("\n" + summarize(report))
    print(f"\nBaseline self-hash verified: {verify_baseline_self_hash(report)}")
    print(f"Baseline report: {report_path}")
    return 0 if (all(report["cp1_summary"].values())
                 and oracle_report["verdict"] == "PASS") else 1


if __name__ == "__main__":
    sys.exit(main())
