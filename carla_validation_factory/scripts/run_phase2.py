"""Phase 2 entry point: run + CARLA recording + SHA-256 evidence hashing."""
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
from src.provenance.hashing import hash_run_folder, write_hashes   # noqa: E402


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> int:
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config/sim_config.yaml"
    cfg = load_config(cfg_path)

    # Create the run folder FIRST so the recorder can write into it.
    run_id, run_path = make_run_dir(cfg["output"]["data_dir"])
    rec_name = cfg.get("recording", {}).get("filename", "recording.log")
    rec_path = os.path.abspath(os.path.join(run_path, rec_name))

    executor = DeterministicExecutor(cfg, recorder_log_path=rec_path)
    executor.connect()
    rows = executor.run()

    # Give the server a moment to flush the recorder file to disk.
    time.sleep(1.0)

    csv_path = write_telemetry(run_path, rows)
    meta = {
        "run_id": run_id,
        "config": cfg,
        "server_version": executor.client.get_server_version(),
        "client_version": executor.client.get_client_version(),
        "n_ticks": len(rows),
        "recording_file": rec_name if os.path.isfile(rec_path) else None,
    }
    meta_path = write_meta(run_path, meta)

    # Hash every artifact that now exists in the run folder.
    artifacts = ["telemetry.csv", "meta.json", rec_name]
    hashes = hash_run_folder(run_path, artifacts)
    hashes_path = write_hashes(run_path, hashes)

    # Report
    print(f"Run complete: {run_id}")
    print(f"Ticks captured: {len(rows)}")
    if rows:
        first, last = rows[0], rows[-1]
        dist = ((last.x - first.x) ** 2 + (last.y - first.y) ** 2) ** 0.5
        print(f"Distance travelled: {dist:.2f} m  Final speed: {last.speed_mps} m/s")

    rec_exists = os.path.isfile(rec_path)
    rec_size = os.path.getsize(rec_path) if rec_exists else 0
    print(f"Recording: {'OK' if rec_exists else 'MISSING'} "
          f"({rec_size} bytes) -> {rec_path}")

    print("Evidence hashes (SHA-256):")
    for name, info in sorted(hashes.items()):
        digest = info.get("sha256")
        short = digest[:16] + "..." if digest else "MISSING"
        print(f"  {name:16s} {short}")
    print(f"Hashes file: {hashes_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())