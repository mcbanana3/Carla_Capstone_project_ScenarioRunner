"""Audit Phase 12 collision evidence before selecting sources for live E5."""

import argparse
import json
from pathlib import Path

from run_cp2_phase7 import FACTORY
from src.provenance.hashing import sha256_file


def verify_hashes(directory, hashes):
    return bool(hashes) and all(
        Path(name).name == name and (directory / name).is_file()
        and sha256_file(directory / name) == expected
        for name, expected in hashes.items()
    )


def audit(path):
    confirmation = json.loads(path.read_text(encoding="utf-8"))
    repeats = confirmation["repetitions"]
    reasons = []
    if len(repeats) != 5 or [row["repeat"] for row in repeats] != list(range(1, 6)):
        reasons.append("five distinct ordered repetitions are required")
    if not verify_hashes(Path(confirmation["source_run"]), confirmation["source_sha256"]):
        reasons.append("source artifact hashes could not be verified")
    for row in repeats:
        number = row["repeat"]
        if row.get("evidence_status") != ["COMPLETE", "COMPLETE"]:
            reasons.append(f"repeat {number}: source or repetition collision evidence is incomplete")
            continue
        reference, candidate = row.get("observed_collision_episodes", ([], []))
        if row.get("collision_mechanism") != "PASS" or not reference or not candidate:
            reasons.append(f"repeat {number}: no positive collision mechanism agreement")
        run_name = row.get("run", "")
        if (not run_name or Path(run_name).name != run_name
                or not verify_hashes(path.parent / run_name, row.get("artifacts_sha256", {}))):
            reasons.append(f"repeat {number}: artifact hashes could not be verified")
    return {"confirmation": path.parent.name, "family": confirmation["family"],
            "repeats": len(repeats), "collision_precheck_passed": not reasons, "reasons": reasons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase12", type=Path, default=FACTORY / "results/cp2/phase12")
    args = parser.parse_args()
    results = [audit(path) for path in sorted(args.phase12.glob("*/confirmation.json"))]
    for result in results:
        print(f"{result['confirmation']} ({result['family']}): "
              f"{'PASS' if result['collision_precheck_passed'] else 'BLOCKED'}")
        for reason in result["reasons"]:
            print(f"  {reason}")
    passed = sum(result["collision_precheck_passed"] for result in results)
    print(f"{passed}/{len(results)} cases passed the collision evidence precheck.")
    return int(passed == 0)


if __name__ == "__main__":
    raise SystemExit(main())
