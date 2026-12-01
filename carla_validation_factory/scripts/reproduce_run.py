"""Re-execute the SAME config N times and verify each against a reference.

This is the core reproducibility experiment (E1): it measures how far
repeated executions diverge, under explicit tolerances. It does NOT assume
determinism -- it quantifies it. Supports a warm-up skip (physics settling)
and a position-tolerance sweep.
"""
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
from src.replay.verifier import (                                  # noqa: E402
    write_verification, compare_traces, tolerance_sweep, load_telemetry,
)


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _execute_once(cfg: dict, run_id: str) -> str:
    """Run once, write telemetry.csv, return its path."""
    _, run_path = make_run_dir(cfg["output"]["data_dir"], run_id)
    executor = DeterministicExecutor(cfg, recorder_log_path=None)
    executor.connect()
    rows = executor.run()
    csv_path = write_telemetry(run_path, rows)
    write_meta(run_path, {
        "run_id": run_id,
        "config": cfg,
        "server_version": executor.client.get_server_version(),
        "client_version": executor.client.get_client_version(),
        "n_ticks": len(rows),
    })
    return csv_path


def main() -> int:
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config/sim_config.yaml"
    cfg = load_config(cfg_path)
    tol = cfg["verification"]
    trials = int(cfg.get("reproduce", {}).get("trials", 3))

    warmup = int(tol.get("warmup_ticks", 0))
    sweep_m = tol.get("tolerance_sweep_m", [0.25, 0.5, 1.0])

    if trials < 1:
        raise ValueError("at least one reproducibility trial is required")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")

    # 1) reference run
    ref_id = f"repro_{stamp}_ref"
    print(f"[reference] executing {ref_id} ...")
    ref_csv = _execute_once(cfg, ref_id)
    ref_rows = load_telemetry(ref_csv)

    # 2) N candidate runs, each verified vs reference
    results = []
    for t in range(1, trials + 1):
        cand_id = f"repro_{stamp}_t{t}"
        print(f"[trial {t}/{trials}] executing {cand_id} ...")
        cand_csv = _execute_once(cfg, cand_id)
        cand_rows = load_telemetry(cand_csv)

        report = compare_traces(ref_rows, cand_rows, tol, warmup=warmup)
        if not report.get("valid"):
            write_verification(os.path.dirname(cand_csv), report)
            raise ValueError(f"invalid comparison: {report}")
        report["sweep"] = tolerance_sweep(ref_rows, cand_rows, sweep_m, warmup)
        report["reference_run"] = ref_id
        report["candidate_run"] = cand_id
        write_verification(os.path.dirname(cand_csv), report)
        results.append((cand_id, report))

        m = report["metrics"]
        print(f"   verdict={report['verdict']}  "
              f"max_pos_err={m['max_pos_err_m']} m  "
              f"final_pos_err={m['final_pos_err_m']} m  "
              f"within_tol={m['frac_ticks_within_tol']*100:.1f}% "
              f"(warmup skipped {m['warmup_skipped']} ticks)")
        print("      sweep: " + ", ".join(
            f"{s['pos_tol_m']}m={s['frac_within']*100:.0f}%"
            for s in report["sweep"]))

    # 3) summary
    n_pass = sum(1 for _, r in results if r["verdict"] == "PASS")
    print("\n===== E1 Reproducibility Summary =====")
    print(f"Reference: {ref_id}")
    print(f"Trials: {trials} | PASS: {n_pass} | FAIL: {trials - n_pass}")
    max_pos = max(r["metrics"]["max_pos_err_m"] for _, r in results)
    print(f"Worst-case max position error (after warmup): {max_pos} m")
    print(f"Warm-up ticks skipped: {warmup}")
    print(f"Tolerances used: {tol}")
    return 0 if n_pass == trials else 1


if __name__ == "__main__":
    sys.exit(main())
