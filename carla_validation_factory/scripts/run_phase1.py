"""Phase 1 entry point: load config, run deterministic executor, save telemetry."""
from __future__ import annotations

import os
import sys

import yaml

sys.path.insert(0, os.path.abspath(os.path.dirname(os.path.dirname(__file__))))

from src.execution.executor import DeterministicExecutor           # noqa: E402
from src.telemetry.writer import (                                 # noqa: E402
    make_run_dir, write_telemetry, write_meta,
)


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> int:
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config/sim_config.yaml"
    cfg = load_config(cfg_path)

    executor = DeterministicExecutor(cfg)
    executor.connect()
    rows = executor.run()

    run_id, run_path = make_run_dir(cfg["output"]["data_dir"])
    csv_path = write_telemetry(run_path, rows)
    meta = {
        "run_id": run_id,
        "config": cfg,
        "server_version": executor.client.get_server_version(),
        "client_version": executor.client.get_client_version(),
        "n_ticks": len(rows),
    }
    write_meta(run_path, meta)

    print(f"Run complete: {run_id}")
    print(f"Ticks captured: {len(rows)}")
    print(f"Telemetry: {csv_path}")
    if rows:
        first, last = rows[0], rows[-1]
        dist = ((last.x - first.x) ** 2 + (last.y - first.y) ** 2) ** 0.5
        print(f"Start pos: ({first.x}, {first.y})  End pos: ({last.x}, {last.y})")
        print(f"Distance travelled: {dist:.2f} m  Final speed: {last.speed_mps} m/s")
    return 0


if __name__ == "__main__":
    sys.exit(main())