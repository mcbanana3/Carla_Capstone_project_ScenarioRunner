"""Offline tests for the hashing/provenance utilities. No CARLA needed."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.provenance.hashing import (
    sha256_file, hash_run_folder, write_hashes, verify_run_folder,
)


def _write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def test_sha256_is_stable(tmp_path):
    p = tmp_path / "a.txt"
    _write(str(p), "hello carla")
    assert sha256_file(str(p)) == sha256_file(str(p))          # deterministic


def test_sha256_changes_when_content_changes(tmp_path):
    p = tmp_path / "a.txt"
    _write(str(p), "hello")
    h1 = sha256_file(str(p))
    _write(str(p), "hello!")
    assert sha256_file(str(p)) != h1


def test_hash_and_verify_roundtrip(tmp_path):
    run = tmp_path
    _write(str(run / "telemetry.csv"), "frame,x\n0,1\n")
    _write(str(run / "meta.json"), "{}")

    hashes = hash_run_folder(str(run), ["telemetry.csv", "meta.json", "missing.log"])
    write_hashes(str(run), hashes)

    # missing file is recorded honestly
    assert hashes["missing.log"]["sha256"] is None

    status = verify_run_folder(str(run))
    assert status["telemetry.csv"] is True
    assert status["meta.json"] is True
    assert status["missing.log"] is False


def test_verify_detects_tampering(tmp_path):
    run = tmp_path
    _write(str(run / "telemetry.csv"), "frame,x\n0,1\n")
    hashes = hash_run_folder(str(run), ["telemetry.csv"])
    write_hashes(str(run), hashes)

    _write(str(run / "telemetry.csv"), "frame,x\n0,999\n")   # tamper
    status = verify_run_folder(str(run))
    assert status["telemetry.csv"] is False