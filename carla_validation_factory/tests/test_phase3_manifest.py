"""Offline tests for the provenance manifest. No CARLA needed."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.provenance.manifest import (
    build_manifest, write_manifest, verify_manifest_self_hash,
    collect_environment,
)

CFG = {
    "carla": {"town": "Town01"},
    "sim": {"seed": 42, "fixed_delta_seconds": 0.05, "duration_seconds": 15.0},
    "ego": {"throttle": 0.5, "steer": 0.0, "brake": 0.0},
    "output": {"data_dir": "data"},
}
HASHES = {
    "telemetry.csv": {"sha256": "a" * 64, "bytes": 100},
    "meta.json": {"sha256": "b" * 64, "bytes": 20},
    "recording.log": {"sha256": "c" * 64, "bytes": 500},
}


def _mk(repo_dir):
    return build_manifest(
        run_id="run_test", config=CFG,
        server_version="0.9.16", client_version="0.9.16",
        hashes=HASHES, repo_dir=repo_dir,
    )


def test_manifest_has_core_sections(tmp_path):
    m = _mk(str(tmp_path))
    for key in ("schema", "run_id", "created_utc", "environment",
                "versions", "determinism", "config", "evidence",
                "manifest_sha256"):
        assert key in m


def test_determinism_inputs_captured(tmp_path):
    m = _mk(str(tmp_path))
    d = m["determinism"]
    assert d["seed"] == 42
    assert d["fixed_delta_seconds"] == 0.05
    assert d["town"] == "Town01"


def test_evidence_hashes_embedded(tmp_path):
    m = _mk(str(tmp_path))
    assert m["evidence"]["telemetry.csv"]["sha256"] == "a" * 64


def test_self_hash_verifies(tmp_path):
    m = _mk(str(tmp_path))
    assert verify_manifest_self_hash(m) is True


def test_self_hash_detects_tampering(tmp_path):
    m = _mk(str(tmp_path))
    m["determinism"]["seed"] = 9999          # tamper after hashing
    assert verify_manifest_self_hash(m) is False


def test_write_and_reload(tmp_path):
    import json
    m = _mk(str(tmp_path))
    path = write_manifest(str(tmp_path), m)
    with open(path, encoding="utf-8") as f:
        reloaded = json.load(f)
    assert verify_manifest_self_hash(reloaded) is True


def test_collect_environment_keys():
    env = collect_environment()
    for key in ("hostname", "os", "python_version", "machine"):
        assert key in env