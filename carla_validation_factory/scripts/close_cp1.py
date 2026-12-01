"""Audit original CP1 evidence and current software without running CARLA.

Writes a new closure report; never rewrites archived experiments.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import socket
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.provenance.hashing import sha256_file, verify_run_folder, hash_run_folder
from src.provenance.manifest import verify_manifest_self_hash
from src.experiments.baseline import verify_baseline_self_hash
from src.replay.verifier import compare_traces, load_telemetry, tolerance_sweep


def audit_archives(data):
    inventories, manifests, baselines = [], [], []
    for path in sorted(data.rglob("hashes.json")):
        inventories.append({"path": str(path.relative_to(REPO)),
                            "checks": verify_run_folder(str(path.parent))})
    for path in sorted(data.rglob("manifest.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        inventories_match = all(
            (path.parent / name).is_file()
            and sha256_file(str(path.parent / name)) == entry.get("sha256")
            for name, entry in doc["evidence"].items())
        manifests.append({"path": str(path.relative_to(REPO)),
                          "self_hash": verify_manifest_self_hash(doc),
                          "artifact_hashes": inventories_match})
    for path in sorted(data.glob("baseline_*/baseline_report.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        cfg = doc["config"]
        ref = load_telemetry(str(path.parent / "run_ref/telemetry.csv"))
        comparisons = [compare_traces(ref, load_telemetry(str(p / "telemetry.csv")),
                                     cfg["verification"], cfg["verification"].get("warmup_ticks", 0))
                       for p in sorted(path.parent.glob("run_v*"))]
        matches = (len(comparisons) == doc["reproducibility"]["replicas"]
                   and sum(c["verdict"] == "PASS" for c in comparisons)
                   == doc["reproducibility"]["pass"])
        baselines.append({"path": str(path.relative_to(REPO)),
                          "self_hash": verify_baseline_self_hash(doc),
                          "replica_summary_matches": matches, "comparisons": comparisons})
    return {"hash_inventories": inventories, "manifests": manifests, "baselines": baselines}


def audit_e1(data):
    reference = data / "repro_20260927_200518_ref"
    ref = load_telemetry(str(reference / "telemetry.csv"))
    cfg = json.loads((reference / "meta.json").read_text(encoding="utf-8"))["config"]
    tol = cfg["verification"]
    reports, matches = [], []
    state_fields = ("x", "y", "z", "yaw_deg", "speed_mps", "throttle", "steer", "brake")
    for path in sorted(data.glob("repro_20260927_200518_t*")):
        cand = load_telemetry(str(path / "telemetry.csv"))
        saved = json.loads((path / "verification.json").read_text(encoding="utf-8"))
        report = compare_traces(ref, cand, tol, tol.get("warmup_ticks", 0))
        matches.append(report["verdict"] == saved["verdict"] and report.get("metrics") == saved["metrics"])
        report["candidate"] = path.name
        report["state_values_identical_at_recorded_precision"] = (
            len(ref) == len(cand) and all(r[k] == c[k] for r, c in zip(ref, cand) for k in state_fields))
        report["csv_bytes_identical"] = (reference / "telemetry.csv").read_bytes() == (path / "telemetry.csv").read_bytes()
        report["sweep"] = tolerance_sweep(ref, cand, tol["tolerance_sweep_m"], tol.get("warmup_ticks", 0))
        errors = [((float(r["x"]) - float(c["x"]))**2 + (float(r["y"]) - float(c["y"]))**2)**.5
                  for r, c in zip(ref, cand)]
        peak = max(range(len(errors)), key=errors.__getitem__)
        report["peak_tick_index"] = peak
        report["peak_sim_time_s"] = float(ref[peak]["sim_time_s"])
        reports.append(report)
    return {"trials": len(reports), "verdicts": dict(Counter(r["verdict"] for r in reports)),
            "saved_metrics_match": bool(matches) and all(matches),
            "state_identical_trials": sum(r["state_values_identical_at_recorded_precision"] for r in reports),
            "csv_identical_trials": sum(r["csv_bytes_identical"] for r in reports),
            "results": reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPO / "results/cp1")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    test = subprocess.run([sys.executable, "-m", "pytest", str(REPO / "tests"), "-q",
                           "-p", "no:cacheprovider", f"--junitxml={output / 'tests.xml'}"],
                          capture_output=True, text=True, check=False)
    (output / "pytest_output.txt").write_text(test.stdout + test.stderr, encoding="utf-8")
    syntax_errors = []
    sources = [p for folder in ("src", "scripts", "tests") for p in (REPO / folder).rglob("*.py")]
    for path in sources:
        try:
            ast.parse(path.read_text(encoding="utf-8-sig"))
        except SyntaxError as exc:
            syntax_errors.append({"path": str(path.relative_to(REPO)), "error": str(exc)})
    archives = audit_archives(REPO / "data")
    e1 = audit_e1(REPO / "data")
    integrity_ok = (bool(archives["hash_inventories"]) and bool(archives["manifests"])
                    and bool(archives["baselines"])
                    and all(all(i["checks"].values()) for i in archives["hash_inventories"])
                    and all(i["self_hash"] and i["artifact_hashes"] for i in archives["manifests"])
                    and all(i["self_hash"] and i["replica_summary_matches"] for i in archives["baselines"]))
    try:
        with socket.create_connection(("127.0.0.1", 2000), timeout=1):
            listening = True
    except OSError:
        listening = False
    passed = test.returncode == 0 and not syntax_errors and integrity_ok and e1["saved_metrics_match"] and e1["trials"] == 20
    source_paths = sorted(str(p.relative_to(REPO)).replace("\\", "/")
                          for group in ("src", "scripts", "tests", "config", "docs")
                          for p in (REPO / group).rglob("*")
                          if p.is_file() and p.suffix in (".py", ".ps1", ".yaml", ".md"))
    source_paths.extend(sorted(p.name for p in REPO.glob("requirements*.txt")))
    source_paths.append("README.md")
    report = {"schema": "carla_validation_factory/cp1_closure/v1",
              "created_utc": datetime.now(timezone.utc).isoformat(),
              "status": "SOFTWARE_AND_ARCHIVED_EVIDENCE_VERIFIED" if passed else "FAILED",
              "scope": "CP1 fixed-control execution, capture, provenance, verification, oracle and baseline",
              "source_fingerprints": hash_run_folder(str(REPO), source_paths),
              "tests": {"exit_code": test.returncode, "junit": "tests.xml", "output": "pytest_output.txt"},
              "syntax": {"files": len(sources), "errors": syntax_errors},
              "archives": archives, "e1": e1,
              "environment": {"python": sys.version, "executable": sys.executable,
                              "packages": {p: importlib.metadata.version(p) for p in ("pytest", "PyYAML", "matplotlib")}},
              "live_acceptance": {"performed": False, "port_2000_listening": listening,
                                  "reason": "This audit is offline; it does not rerun the modified pipeline in CARLA."},
              "limitations": ["Archived runs predate raw oracle-input persistence; their missing inputs are not reconstructed.",
                              "Native recording replay was not revalidated by this offline audit.",
                              "Lane distance is a lane-centre proxy; near-miss is inactive in single-actor experiments.",
                              "Nominal 6-second baseline does not cover a full configured stuck window.",
                              "Hashing detects changes relative to recorded digests; it is not a digital signature."]}
    (output / "closure_report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(report["status"])
    print(test.stdout.strip())
    print(f"Archive inventories={len(archives['hash_inventories'])}, manifests={len(archives['manifests'])}, baselines={len(archives['baselines'])}")
    print(f"E1: {e1['verdicts']}; state-identical={e1['state_identical_trials']}; CSV-identical={e1['csv_identical_trials']}")
    print(f"Report: {output / 'closure_report.json'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
