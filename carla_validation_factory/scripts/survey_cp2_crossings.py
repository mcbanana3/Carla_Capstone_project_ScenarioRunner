"""Survey crossing-lane candidates on the live Town01 map."""

import json
from pathlib import Path
import sys

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))
from src.execution.scenario_adapter import prepared_world
from src.scenarios.crossing_survey import survey_crossings
from src.telemetry.writer import make_run_dir


def main():
    import carla

    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(30.0)
    versions = [client.get_client_version(), client.get_server_version()]
    if versions != ["0.9.16", "0.9.16"]:
        raise RuntimeError(f"expected CARLA 0.9.16 client and server, got {versions}")
    with prepared_world(client, "Town01", 42) as (world, setup):
        candidates = list(survey_crossings(world.get_map(), carla.LaneType.Driving))
    _, folder = make_run_dir(str(FACTORY / "results/cp2/phase10"))
    output = Path(folder) / "crossing_survey.json"
    output.write_text(json.dumps({
        "schema": "carla_validation_factory/crossing_survey/v1",
        "status": "CANDIDATES_FOUND" if candidates else "NO_CANDIDATES",
        "carla_versions": versions,
        "setup": setup,
        "candidate_count": len(candidates),
        "candidates": candidates,
        "validation": "Geometric survey. Traffic control and live spawn validation pending.",
    }, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Crossing candidates: {len(candidates)}")
    print(f"Crossing survey: {output}")
    return 0 if candidates else 1


if __name__ == "__main__":
    raise SystemExit(main())
