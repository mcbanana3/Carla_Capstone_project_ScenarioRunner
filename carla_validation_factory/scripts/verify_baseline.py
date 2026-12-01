"""Offline acceptance check of a complete closure-revision baseline folder."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.experiments.acceptance import verify_baseline_folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline_folder", type=Path)
    args = parser.parse_args()
    try:
        checks = verify_baseline_folder(args.baseline_folder)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"verified": False, "reason": str(exc)}, indent=2))
        return 1
    print(json.dumps(checks, indent=2))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
