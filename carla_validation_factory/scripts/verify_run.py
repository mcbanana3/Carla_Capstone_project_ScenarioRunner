"""Offline integrity and oracle rejudgment for a newly sealed CP1 run."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.provenance.evidence import verify_sealed_run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_path", type=Path)
    args = parser.parse_args()
    try:
        checks = verify_sealed_run(args.run_path)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"verified": False, "reason": str(exc)}, indent=2))
        return 1
    print(json.dumps(checks, indent=2))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
