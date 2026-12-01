"""SHA-256 hashing utilities for evidence integrity.

Produces a hashes.json mapping each artifact filename to its SHA-256
digest and byte size. This is the tamper-evidence foundation for the
provenance manifest built in Phase 3.
"""
from __future__ import annotations

import hashlib
import json
import os


def sha256_file(path: str, chunk_size: int = 1 << 20) -> str:
    """Return the SHA-256 hex digest of a file, read in chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_run_folder(run_path: str, filenames: list[str]) -> dict:
    """Hash the given filenames inside run_path.

    Returns a dict: {filename: {"sha256": ..., "bytes": ...}} for files
    that exist. Missing files are recorded with an explicit note so the
    manifest is honest about what was captured.
    """
    result: dict[str, dict] = {}
    for name in filenames:
        p = os.path.join(run_path, name)
        if os.path.isfile(p):
            result[name] = {
                "sha256": sha256_file(p),
                "bytes": os.path.getsize(p),
            }
        else:
            result[name] = {"sha256": None, "bytes": None, "note": "missing"}
    return result


def write_hashes(run_path: str, hashes: dict, filename: str = "hashes.json") -> str:
    """Write the hashes mapping to run_path/hashes.json. Returns the path."""
    out = os.path.join(run_path, filename)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(hashes, f, indent=2, sort_keys=True)
    return out


def verify_run_folder(run_path: str, hashes_file: str = "hashes.json") -> dict:
    """Re-hash artifacts and compare against a stored hashes.json.

    Returns {filename: bool} where True means the current file matches
    the recorded hash. Used later to prove evidence was not altered.
    """
    with open(os.path.join(run_path, hashes_file), encoding="utf-8") as f:
        recorded = json.load(f)

    status: dict[str, bool] = {}
    for name, info in recorded.items():
        p = os.path.join(run_path, name)
        if info.get("sha256") is None:
            status[name] = False
            continue
        status[name] = (os.path.isfile(p) and sha256_file(p) == info["sha256"]
                        and os.path.getsize(p) == info.get("bytes"))
    return status
