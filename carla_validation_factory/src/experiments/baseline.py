"""Assemble a consolidated baseline report from CP1 module outputs.

This module does not run the simulator; it takes already-computed results
(manifest, oracle verdict, reproducibility summary) and produces a single
baseline_report.json plus a human-readable summary string.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from src.provenance.manifest import verify_manifest_self_hash


def _canonical_bytes(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def assemble_baseline(
    baseline_id: str,
    config: dict,
    manifest: dict,
    oracle_report: dict,
    reproducibility: dict,
    evidence_checks: dict | None = None,
) -> dict:
    """Combine module outputs into one baseline record with a self-hash."""
    evidence = manifest.get("evidence", {})
    checks = evidence_checks or {}
    report = {
        "schema": "carla_validation_factory/baseline/v1",
        "baseline_id": baseline_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "config": config,
        "reference_run": {
            "run_id": manifest.get("run_id"),
            "manifest_sha256": manifest.get("manifest_sha256"),
            "evidence": manifest.get("evidence"),
            "versions": manifest.get("versions"),
            "environment": manifest.get("environment"),
        },
        "oracle": {
            "verdict": oracle_report.get("verdict"),
            "category": oracle_report.get("category"),
            "critical": oracle_report.get("critical"),
            "collision_count": oracle_report.get("collision", {}).get("count"),
        },
        "reproducibility": reproducibility,
        "integrity": {"manifest_self_hash": verify_manifest_self_hash(manifest),
                      "reference_evidence": checks},
        "cp1_summary": {
            "execution": oracle_report.get("n_ticks", 0) > 0,
            "telemetry": bool(evidence.get("telemetry.csv", {}).get("sha256")),
            "recording": bool(evidence.get(config.get("recording", {}).get(
                "filename", "recording.log"), {}).get("sha256")) and checks.get("artifact_hashes", False),
            "provenance": verify_manifest_self_hash(manifest) and bool(checks) and all(checks.values()),
            "replay_verification": bool(reproducibility.get("evaluated"))
                and reproducibility.get("replicas", 0) > 0
                and reproducibility.get("pass") == reproducibility.get("replicas"),
            "failure_oracle": oracle_report.get("verdict") in ("PASS", "FAIL")
                and checks.get("oracle_rejudgment", False),
        },
    }
    report["baseline_sha256"] = hashlib.sha256(
        _canonical_bytes(report)).hexdigest()
    return report


def write_baseline(out_dir: str, report: dict,
                   filename: str = "baseline_report.json") -> str:
    out = os.path.join(out_dir, filename)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    return out


def verify_baseline_self_hash(report: dict) -> bool:
    recorded = report.get("baseline_sha256")
    if not recorded:
        return False
    copy = {k: v for k, v in report.items() if k != "baseline_sha256"}
    return hashlib.sha256(_canonical_bytes(copy)).hexdigest() == recorded


def summarize(report: dict) -> str:
    """Human-readable one-screen summary of the baseline."""
    o = report["oracle"]
    r = report["reproducibility"]
    ref = report["reference_run"]
    lines = [
        f"Baseline: {report['baseline_id']}",
        f"  Reference run: {ref['run_id']}",
        f"  CARLA: {ref.get('versions', {}).get('carla_server')} "
        f"(client {ref.get('versions', {}).get('carla_client')})",
        f"  Oracle verdict: {o['verdict']} ({o['category']}, "
        f"collisions={o['collision_count']})",
        f"  Reproducibility: {r.get('pass', '?')}/{r.get('replicas', '?')} "
        f"replicas within tolerance; "
        f"worst max_pos_err={r.get('worst_max_pos_err_m', '?')} m",
        f"  Manifest self-hash OK: {report.get('integrity', {}).get('manifest_self_hash', 'not verified')}",
        f"  Baseline self-hash: {report['baseline_sha256'][:16]}...",
    ]
    cp1 = report["cp1_summary"]
    done = sum(1 for v in cp1.values() if v)
    lines.append(f"  CP1 modules exercised: {done}/{len(cp1)}")
    return "\n".join(lines)
