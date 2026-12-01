"""Exercise baseline orchestration with a fake simulator; no physics claims."""
import importlib.util
import json
from pathlib import Path
import sys
import types

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.telemetry.collector import TelemetryRow
from src.provenance.evidence import verify_sealed_run
from src.provenance.hashing import verify_run_folder
from src.experiments.baseline import verify_baseline_self_hash
from src.experiments.acceptance import verify_baseline_folder


def test_baseline_writes_bound_oracle_and_replica_evidence(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]

    class FakeExecutor:
        def __init__(self, cfg, recorder_log_path=None):
            self.cfg = cfg
            self.recorder_log_path = recorder_log_path
            self.client = types.SimpleNamespace(get_server_version=lambda: "0.9.16",
                                                get_client_version=lambda: "0.9.16")
            self.collision_events = []
            self.distances_to_road = [.1] * 120

        def connect(self):
            pass

        def run(self):
            if self.recorder_log_path:
                Path(self.recorder_log_path).write_bytes(b"FAKE recorder integration fixture")
            return [TelemetryRow(i, (i + 1) * .05, i * .1, 0, 0, 0, 2, .35, 0, 0)
                    for i in range(120)]

    stub = types.ModuleType("src.execution.executor")
    stub.DeterministicExecutor = FakeExecutor
    monkeypatch.setitem(sys.modules, "src.execution.executor", stub)
    spec = importlib.util.spec_from_file_location("baseline_under_test", repo / "scripts/run_baseline.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.time, "sleep", lambda _: None)
    config = yaml.safe_load((repo / "config/baseline_config.yaml").read_text())
    config["output"]["data_dir"] = str(tmp_path / "data")
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(config))
    monkeypatch.setattr(sys, "argv", ["run_baseline.py", str(cfg_path)])
    assert module.main() == 0
    folder = next((tmp_path / "data").glob("baseline_*"))
    report = json.loads((folder / "baseline_report.json").read_text())
    assert all(report["cp1_summary"].values())
    assert verify_baseline_self_hash(report)
    assert all(verify_sealed_run(folder / "run_ref").values())
    assert len(report["reproducibility"]["runs"]) == 3
    for replica in report["reproducibility"]["runs"]:
        assert all(verify_run_folder(str(folder / replica["run_id"])).values())
        assert replica["report"]["verdict"] == "PASS"
    assert all(verify_baseline_folder(folder).values())
    replica_path = folder / "run_v1/telemetry.csv"
    replica_path.write_text(replica_path.read_text().replace("0.35", "0.99"))
    assert not verify_baseline_folder(folder)["replica_integrity_and_recomputation"]


def test_existing_run_directory_cannot_be_overwritten(tmp_path):
    import pytest
    from src.telemetry.writer import make_run_dir
    make_run_dir(str(tmp_path), "existing")
    with pytest.raises(FileExistsError):
        make_run_dir(str(tmp_path), "existing")
