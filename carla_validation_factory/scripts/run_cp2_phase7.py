"""Run the actor-free CP2 reset and ScenarioRunner tick smoke on a dedicated server."""

import argparse
from importlib.metadata import distributions
import json
import math
from pathlib import Path
import subprocess
import sys
import traceback
from types import SimpleNamespace


FACTORY = Path(__file__).resolve().parents[1]
REPO = FACTORY.parent
RPC_TIMEOUT_SECONDS = 30.0
sys.path.insert(0, str(FACTORY))

from src.execution.scenario_adapter import prepared_world
from src.provenance.hashing import sha256_file
from src.telemetry.writer import make_run_dir


def source_hashes(root):
    return {
        path.relative_to(root).as_posix(): sha256_file(path)
        for path in sorted(root.rglob("*.py"))
    }


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True).strip()


def smoke(client):
    import py_trees
    from srunner.scenariomanager.carla_data_provider import CarlaDataProvider
    from srunner.scenariomanager.scenario_manager import ScenarioManager

    original = client.get_world().get_settings()
    with prepared_world(client, "Town01", 42) as (world, setup):
        frames = []
        seconds = []

        class Observe(py_trees.behaviour.Behaviour):
            def update(self):
                snapshot = world.get_snapshot()
                frames.append(snapshot.frame)
                seconds.append(snapshot.timestamp.elapsed_seconds)
                return py_trees.common.Status.SUCCESS if len(frames) == 4 else py_trees.common.Status.RUNNING

        observer = Observe("Phase 7 tick observation")
        manager = ScenarioManager(sync_mode=True, timeout=RPC_TIMEOUT_SECONDS + 5.0)
        CarlaDataProvider.set_client(client)
        CarlaDataProvider.set_world(world)
        try:
            manager.load_scenario(SimpleNamespace(
                scenario_tree=observer, ego_vehicles=[], other_actors=[], terminate=lambda: None,
            ))
            manager.run_scenario()
        except (Exception, KeyboardInterrupt):
            manager.stop_scenario()
            manager.cleanup()
            raise
        if len(frames) != 4 or any(b - a != 1 for a, b in zip(frames, frames[1:])):
            raise RuntimeError(f"expected four consecutive manager snapshots, got {frames}")
        if any(not math.isclose(b - a, setup["fixed_delta_seconds"], abs_tol=1e-6)
               for a, b in zip(seconds, seconds[1:])):
            raise RuntimeError(f"unexpected simulation times: {seconds}")
    restored = client.get_world().get_settings()
    for field in ("synchronous_mode", "fixed_delta_seconds", "substepping",
                  "max_substep_delta_time", "max_substeps"):
        if getattr(restored, field) != getattr(original, field):
            raise RuntimeError(f"world setting was not restored: {field}")
    return {**setup, "world_frames": frames, "simulation_seconds": seconds,
            "world_settings_restored": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carla-root", type=Path, required=True)
    args = parser.parse_args()
    vendor = REPO / "scenario_runner"
    agents = args.carla_root.resolve() / "PythonAPI" / "carla"
    sys.path[:0] = [str(vendor), str(agents)]
    _, output = make_run_dir(str(FACTORY / "results" / "cp2" / "phase7"))
    report_path = Path(output) / "live_smoke.json"
    report = {"schema": "carla_validation_factory/cp2-phase7-smoke/v1", "runs": []}
    try:
        import carla
        from agents.navigation.basic_agent import BasicAgent
        from srunner.scenariomanager.scenario_manager import ScenarioManager

        report["provenance"] = {
            "repository_commit": git("rev-parse", "HEAD"),
            "repository_object_format": git("rev-parse", "--show-object-format"),
            "repository_dirty": bool(git("status", "--porcelain")),
            "phase7_code_sha256": {
                path.relative_to(REPO).as_posix(): sha256_file(path)
                for path in (Path(__file__).resolve(), FACTORY / "src/execution/scenario_adapter.py")
            },
            "documented_scenario_runner_upstream_commit": "94ff3b8af752bad2b9d464ad5105868906aa34c0",
            "vendored_carla_ver_sha256": sha256_file(vendor / "CARLA_VER"),
            "scenario_runner_python_sha256": source_hashes(vendor / "srunner"),
            "agents_python_sha256": source_hashes(agents / "agents"),
            "imports": {"controller": BasicAgent.__module__, "manager": ScenarioManager.__module__},
            "python": sys.version,
            "packages": dict(sorted((dist.metadata["Name"], dist.version) for dist in distributions())),
        }
        client = carla.Client("127.0.0.1", 2000)
        client.set_timeout(RPC_TIMEOUT_SECONDS)
        report["versions"] = {"client": client.get_client_version(), "server": client.get_server_version()}
        if set(report["versions"].values()) != {"0.9.16"}:
            raise RuntimeError(f"expected CARLA 0.9.16: {report['versions']}")
        for _ in range(2):
            report["runs"].append(smoke(client))
        if report["runs"][0]["opendrive_sha256"] != report["runs"][1]["opendrive_sha256"]:
            raise RuntimeError("OpenDRIVE digest differs across resets")
        report["status"] = "PASS"
    except (Exception, KeyboardInterrupt) as exc:
        report["status"] = "FAIL"
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(f"Phase 7 report: {report_path}")


if __name__ == "__main__":
    main()
