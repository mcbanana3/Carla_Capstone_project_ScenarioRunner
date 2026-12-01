"""Replays a CARLA recording.log using the server's replay feature.

This is primarily for visualization / demonstration: CARLA re-enacts the
recorded run. It does not by itself produce a telemetry CSV (that is what
re-execution in reproduce_run.py is for), but it proves the recording is
valid and replayable, and it's great for reviewer footage.
"""
from __future__ import annotations

import os
import time

import carla


def replay(client: "carla.Client", abs_log_path: str,
           start: float = 0.0, duration: float = 0.0,
           follow_id: int = 0) -> str:
    """Trigger a replay of the recording. Returns the server's info string."""
    if not os.path.isfile(abs_log_path):
        raise FileNotFoundError(abs_log_path)
    # duration=0 means replay the whole file; follow_id=0 = no camera follow
    info = client.replay_file(abs_log_path, start, duration, follow_id)
    return info


def show_file_info(client: "carla.Client", abs_log_path: str) -> str:
    """Return CARLA's human-readable summary of what's in the recording."""
    return client.show_recorder_file_info(abs_log_path, True)