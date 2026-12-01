"""Phase 3 entry point: run + record + hash + build provenance manifest."""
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
from src.provenance.manifest import (                              # noqa: E402
    build_manifest, write_manifest, verify_manifest_self_hash,
)

REPO_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
# adjust if your ScenarioRunner clone lives elsewhere
SCENARIO_RUNNER_DIR = os.path.abspath(
    os.path.join(REPO_DIR, "..", "scenario_runner")
)


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> int:
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config/sim_config.yaml"
    cfg = load_config(cfg_path)

    run_id, run_path = make_run_dir(cfg["output"]["data_dir"])
    rec_name = cfg.get("recording", {}).get("filename", "recording.log")
    rec_path = os.path.abspath(os.path.join(run_path, rec_name))

    executor = DeterministicExecutor(cfg, recorder_log_path=rec_path)
    executor.connect()
    rows = executor.run()
    time.sleep(1.0)  # let server flush recorder

    write_telemetry(run_path, rows)
    write_meta(run_path, {
        "run_id": run_id,
        "config": cfg,
        "server_version": executor.client.get_server_version(),
        "client_version": executor.client.get_client_version(),
        "n_ticks": len(rows),
        "recording_file": rec_name if os.path.isfile(rec_path) else None,
    })

    # Hash all evidence artifacts
    artifacts = ["telemetry.csv", "meta.json", rec_name]
    hashes = hash_run_folder(run_path, artifacts)
    write_hashes(run_path, hashes)

    # Build + write manifest
    sr_dir = SCENARIO_RUNNER_DIR if os.path.isdir(SCENARIO_RUNNER_DIR) else None
    manifest = build_manifest(
        run_id=run_id,
        config=cfg,
        server_version=executor.client.get_server_version(),
        client_version=executor.client.get_client_version(),
        hashes=hashes,
        repo_dir=REPO_DIR,
        scenario_runner_dir=sr_dir,
        extra={"n_ticks": len(rows)},
    )
    manifest_path = write_manifest(run_path, manifest)

    # Report
    print(f"Run complete: {run_id}")
    print(f"Ticks captured: {len(rows)}")
    env = manifest["environment"]
    ver = manifest["versions"]
    print(f"Env: {env['os']} | Python {env['python_version']} | GPU {env['gpu']}")
    print(f"CARLA server/client: {ver['carla_server']} / {ver['carla_client']}")
    print(f"Repo git commit: {ver['repo_git_commit']} (dirty={ver['repo_git_dirty']})")
    print(f"ScenarioRunner commit: {ver['scenario_runner_git_commit']}")
    print("Evidence:")
    for name, info in sorted(hashes.items()):
        d = info.get("sha256")
        print(f"  {name:16s} {(d[:16] + '...') if d else 'MISSING'}")
    print(f"Manifest self-hash: {manifest['manifest_sha256'][:16]}...")
    print(f"Manifest verified: {verify_manifest_self_hash(manifest)}")
    print(f"Manifest file: {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())