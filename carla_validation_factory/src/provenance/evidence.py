"""Persist oracle inputs and bind every reference artifact to a manifest."""
from __future__ import annotations

import json
import math
from pathlib import Path

from src.oracle.oracle import evaluate, load_telemetry, write_oracle
from src.provenance.hashing import hash_run_folder, write_hashes, verify_run_folder
from src.provenance.manifest import build_manifest, write_manifest, verify_manifest_self_hash


def save_oracle_inputs(run_path, collision_events, distances_to_road, others=None):
    inputs = {"schema": "carla_validation_factory/oracle_inputs/v1",
              "collision_events": collision_events,
              "distances_to_road": distances_to_road, "others": others or {}}
    path = Path(run_path) / "oracle_inputs.json"
    path.write_text(json.dumps(inputs, indent=2, sort_keys=True, allow_nan=False), encoding="utf-8")
    return path


def rejudge_run(run_path, config):
    path = Path(run_path)
    inputs = json.loads((path / "oracle_inputs.json").read_text(encoding="utf-8"))
    if inputs.get("schema") != "carla_validation_factory/oracle_inputs/v1":
        raise ValueError("unsupported oracle input schema")
    telemetry = load_telemetry(str(path / "telemetry.csv"))
    dt = float(config["sim"]["fixed_delta_seconds"])
    duration = float(config["sim"]["duration_seconds"])
    if not math.isfinite(dt) or not math.isfinite(duration) or dt <= 0 or duration < dt:
        raise ValueError("invalid simulation duration or timestep")
    if len(telemetry) != int(round(duration / dt)):
        raise ValueError("telemetry length does not match configured duration")
    for i, row in enumerate(telemetry):
        if "sim_time_s" in row and not math.isclose(float(row["sim_time_s"]),
                (i + 1) * dt, rel_tol=0, abs_tol=0.000051):
            raise ValueError("telemetry does not match the configured simulation clock")
    return evaluate(telemetry, config["oracle"],
                    inputs["collision_events"], inputs["distances_to_road"], inputs["others"])


def seal_run(run_path, config, server_version, client_version, repo_dir, scenario_runner_dir=None):
    """Evaluate saved inputs first, then hash artifacts and build the manifest."""
    path = Path(run_path)
    report = rejudge_run(path, config)
    if report["verdict"] not in ("PASS", "FAIL"):
        raise ValueError(f"cannot seal incomplete oracle evidence: {report}")
    write_oracle(str(path), report)
    names = ["telemetry.csv", "meta.json", "oracle_inputs.json", "oracle.json"]
    if config.get("recording", {}).get("enabled"):
        names.append(config["recording"].get("filename", "recording.log"))
    hashes = hash_run_folder(str(path), names)
    if any(not entry["sha256"] or not entry["bytes"] for entry in hashes.values()):
        raise ValueError("required reference evidence missing or empty")
    write_hashes(str(path), hashes)
    # A source fingerprint remains available even outside a git checkout.
    source_root = Path(repo_dir)
    source_names = sorted(str(p.relative_to(source_root)).replace("\\", "/")
                          for folder in ("src", "scripts", "config")
                          for p in (source_root / folder).rglob("*")
                          if p.is_file() and p.suffix in (".py", ".yaml"))
    source_names.extend(sorted(p.name for p in source_root.glob("requirements*.txt")))
    manifest = build_manifest(
        run_id=path.name, config=config, server_version=server_version,
        client_version=client_version, hashes=hashes, repo_dir=str(repo_dir),
        scenario_runner_dir=scenario_runner_dir,
        extra={"n_ticks": len(load_telemetry(str(path / "telemetry.csv"))),
               "source_files": hash_run_folder(str(source_root), source_names)})
    write_manifest(str(path), manifest)
    return manifest, report


def verify_sealed_run(run_path):
    """Verify both hash inventories, the manifest, and offline oracle replay."""
    path = Path(run_path)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    hashes = json.loads((path / "hashes.json").read_text(encoding="utf-8"))
    recorded = json.loads((path / "oracle.json").read_text(encoding="utf-8"))
    required = {"telemetry.csv", "meta.json", "oracle_inputs.json", "oracle.json"}
    if manifest["config"].get("recording", {}).get("enabled"):
        required.add(manifest["config"]["recording"].get("filename", "recording.log"))
    return {
        "manifest_self_hash": verify_manifest_self_hash(manifest),
        "inventory_bound": required <= hashes.keys() and hashes == manifest["evidence"],
        "artifact_hashes": bool(hashes) and all(verify_run_folder(str(path)).values()),
        "oracle_rejudgment": recorded == rejudge_run(path, manifest["config"]),
    }
