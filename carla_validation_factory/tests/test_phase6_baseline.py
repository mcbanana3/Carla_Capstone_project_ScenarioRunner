"""Offline tests for the baseline report assembler. No CARLA needed."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.experiments.baseline import (
    assemble_baseline, write_baseline, verify_baseline_self_hash, summarize,
)

CFG = {"carla": {"town": "Town01"}, "sim": {"seed": 42}}
MANIFEST = {
    "run_id": "run_ref",
    "manifest_sha256": "a" * 64,
    "evidence": {"recording.log": {"sha256": "b" * 64, "bytes": 10},
                 "telemetry.csv": {"sha256": "c" * 64, "bytes": 20}},
    "versions": {"carla_server": "0.9.16", "carla_client": "0.9.16"},
    "environment": {"gpu": "RTX 4060"},
}
ORACLE = {"verdict": "PASS", "category": "nominal", "critical": False,
          "collision": {"count": 0}, "n_ticks": 120}
REPRO = {"evaluated": True, "replicas": 3, "pass": 3,
         "worst_max_pos_err_m": 0.0}


def _mk():
    import hashlib
    import json
    manifest = {k: v for k, v in MANIFEST.items() if k != "manifest_sha256"}
    manifest["manifest_sha256"] = hashlib.sha256(json.dumps(
        manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return assemble_baseline("baseline_test", CFG, manifest, ORACLE, REPRO,
                             {"artifact_hashes": True, "oracle_rejudgment": True,
                              "inventory_bound": True, "manifest_self_hash": True})


def test_report_core_fields():
    r = _mk()
    for k in ("schema", "baseline_id", "reference_run", "oracle",
              "reproducibility", "cp1_summary", "baseline_sha256"):
        assert k in r


def test_cp1_summary_all_true():
    r = _mk()
    assert all(r["cp1_summary"].values())      # every CP1 module exercised


def test_oracle_and_repro_embedded():
    r = _mk()
    assert r["oracle"]["verdict"] == "PASS"
    assert r["reproducibility"]["pass"] == 3


def test_self_hash_verifies():
    assert verify_baseline_self_hash(_mk()) is True


def test_self_hash_detects_tampering():
    r = _mk()
    r["oracle"]["verdict"] = "FAIL"           # tamper after hashing
    assert verify_baseline_self_hash(r) is False


def test_write_and_reload(tmp_path):
    import json
    r = _mk()
    p = write_baseline(str(tmp_path), r)
    with open(p, encoding="utf-8") as f:
        reloaded = json.load(f)
    assert verify_baseline_self_hash(reloaded) is True


def test_summary_is_string():
    s = summarize(_mk())
    assert "Baseline:" in s and "Oracle verdict:" in s


def test_unverified_manifest_does_not_claim_completion():
    report = assemble_baseline("bad", CFG, MANIFEST, ORACLE, REPRO)
    assert not report["cp1_summary"]["provenance"]
    assert not report["cp1_summary"]["failure_oracle"]
    assert "Manifest self-hash OK: False" in summarize(report)


def test_zero_or_failed_replicas_do_not_claim_completion():
    for repro in ({"evaluated": True, "replicas": 0, "pass": 0},
                  {"evaluated": True, "replicas": 3, "pass": 2}):
        report = assemble_baseline("bad", CFG, MANIFEST, ORACLE, repro)
        assert not report["cp1_summary"]["replay_verification"]
