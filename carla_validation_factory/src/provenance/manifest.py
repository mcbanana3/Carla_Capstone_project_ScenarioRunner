"""Builds a provenance manifest binding environment, versions, config,
determinism inputs, and evidence hashes into a single tamper-evident record.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone


def _run_cmd(args: list[str]) -> str | None:
    """Best-effort: return stripped stdout of a command, or None on failure."""
    try:
        out = subprocess.run(
            args, capture_output=True, text=True, timeout=15, check=False,
        )
        if out.returncode == 0:
            return out.stdout.strip()
        return None
    except Exception:
        return None


def _git_commit(repo_dir: str) -> str | None:
    return _run_cmd(["git", "-C", repo_dir, "rev-parse", "HEAD"])


def _git_dirty(repo_dir: str) -> bool | None:
    status = _run_cmd(["git", "-C", repo_dir, "status", "--porcelain"])
    if status is None:
        return None
    return len(status) > 0


def _package_version(name: str) -> str | None:
    try:
        import importlib.metadata as md
        return md.version(name)
    except Exception:
        return None


def _gpu_name() -> str | None:
    out = _run_cmd(["nvidia-smi", "--query-gpu=name",
                    "--format=csv,noheader"])
    if out:
        return out.splitlines()[0].strip()
    return None


def collect_environment() -> dict:
    """Best-effort snapshot of the host environment."""
    return {
        "hostname": platform.node(),
        "os": platform.platform(),
        "python_version": sys.version.split()[0],
        "cpu": platform.processor() or None,
        "gpu": _gpu_name(),
        "machine": platform.machine(),
    }


def collect_versions(server_version: str, client_version: str,
                     repo_dir: str, scenario_runner_dir: str | None) -> dict:
    """Version + git provenance for the run."""
    return {
        "carla_server": server_version,
        "carla_client": client_version,
        "carla_package": _package_version("carla"),
        "repo_git_commit": _git_commit(repo_dir),
        "repo_git_dirty": _git_dirty(repo_dir),
        "scenario_runner_git_commit": (
            _git_commit(scenario_runner_dir) if scenario_runner_dir else None
        ),
        "packages": {
            "numpy": _package_version("numpy"),
            "pyyaml": _package_version("pyyaml"),
        },
    }


def _canonical_bytes(obj: dict) -> bytes:
    """Deterministic JSON encoding for hashing (sorted keys, no whitespace)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def build_manifest(
    run_id: str,
    config: dict,
    server_version: str,
    client_version: str,
    hashes: dict,
    repo_dir: str,
    scenario_runner_dir: str | None = None,
    extra: dict | None = None,
) -> dict:
    """Assemble the manifest dict and embed a self-hash."""
    manifest = {
        "schema": "carla_validation_factory/provenance/v1",
        "run_id": run_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "environment": collect_environment(),
        "versions": collect_versions(
            server_version, client_version, repo_dir, scenario_runner_dir,
        ),
        "determinism": {
            "seed": config.get("sim", {}).get("seed"),
            "fixed_delta_seconds": config.get("sim", {}).get("fixed_delta_seconds"),
            "duration_seconds": config.get("sim", {}).get("duration_seconds"),
            "town": config.get("carla", {}).get("town"),
            "spawn_strategy": "first_spawn_point_index_0",
            "ego_control": {
                "throttle": config.get("ego", {}).get("throttle"),
                "steer": config.get("ego", {}).get("steer"),
                "brake": config.get("ego", {}).get("brake"),
            },
        },
        "config": config,
        "evidence": hashes,
    }
    if extra:
        manifest["extra"] = extra

    # Self-hash: over the manifest WITHOUT the self-hash field.
    manifest_sha = hashlib.sha256(_canonical_bytes(manifest)).hexdigest()
    manifest["manifest_sha256"] = manifest_sha
    return manifest


def write_manifest(run_path: str, manifest: dict,
                   filename: str = "manifest.json") -> str:
    out = os.path.join(run_path, filename)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    return out


def verify_manifest_self_hash(manifest: dict) -> bool:
    """Recompute the self-hash and compare to the stored value."""
    recorded = manifest.get("manifest_sha256")
    if not recorded:
        return False
    copy = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    return hashlib.sha256(_canonical_bytes(copy)).hexdigest() == recorded