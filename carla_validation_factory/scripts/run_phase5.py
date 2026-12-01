"""Phase 5: run + evidence + provenance + independent failure oracle."""
from __future__ import annotations

import os
import sys
import time

import yaml

sys.path.insert(0, os.path.abspath(os.path.dirname(os.path.dirname(__file__))))

from src.execution.executor import DeterministicExecutor           # noqa: E402
from src.telemetry.writer import (                                 # noqa: E402
    make_run_dir, write_telemetry, write_meta,
)
from src.provenance.evidence import save_oracle_inputs, seal_run, verify_sealed_run


def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> int:
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config/sim_config.yaml"
    cfg = load_config(cfg_path)

    run_id, run_path = make_run_dir(cfg["output"]["data_dir"])
    rec_name = cfg.get("recording", {}).get("filename", "recording.log")
    rec_path = os.path.abspath(os.path.join(run_path, rec_name))

    ex = DeterministicExecutor(cfg, recorder_log_path=rec_path)
    ex.connect()
    rows = ex.run()
    time.sleep(1.0)

    write_telemetry(run_path, rows)
    write_meta(run_path, {
        "run_id": run_id, "config": cfg,
        "server_version": ex.client.get_server_version(),
        "client_version": ex.client.get_client_version(),
        "n_ticks": len(rows),
    })

    oracle_cfg = cfg.get("oracle", {
        "offroad_tol_m": 2.0, "nearmiss_dist_m": 2.0,
        "stuck_speed_mps": 0.1, "stuck_window_ticks": 100,
        "stuck_after_tick": 40,
    })
    cfg["oracle"] = oracle_cfg
    save_oracle_inputs(run_path, ex.collision_events, ex.distances_to_road)
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _, report = seal_run(run_path, cfg, ex.client.get_server_version(),
                         ex.client.get_client_version(), repo)
    checks = verify_sealed_run(run_path)
    if not all(checks.values()):
        raise ValueError(f"evidence verification failed: {checks}")
    oracle_path = os.path.join(run_path, "oracle.json")

    print(f"Run complete: {run_id}")
    print(f"Ticks: {len(rows)}")
    print(f"Oracle verdict: {report['verdict']}  category: {report['category']}")
    print(f"  collision: {report['collision']['collision']} "
          f"(count={report['collision']['count']})")
    o = report["offroad"]
    if o.get("evaluated"):
        print(f"  offroad: {o['offroad']} "
              f"(max dist from road={o['max_dist_from_road_m']} m)")
    print(f"  stuck: {report['stuck']['stuck']}")
    print(f"Oracle report: {oracle_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
