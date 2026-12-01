"""Replay a recorded run (recording.log) in CARLA for visualization.

Usage:
  python scripts/replay_run.py data/<run_id>/recording.log
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.dirname(os.path.dirname(__file__))))

import carla                                                        # noqa: E402
from src.replay.player import replay, show_file_info               # noqa: E402

def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python scripts/replay_run.py <recording.log> [follow_actor_id]")
        return 2
    log_path = os.path.abspath(sys.argv[1])
    follow_id = int(sys.argv[2]) if len(sys.argv) > 2 else 0

    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(60.0)

    print("Recording info:")
    print(show_file_info(client, log_path))

    print(f"Starting replay (follow_id={follow_id})... watch the CARLA window.")
    info = replay(client, log_path, start=0.0, duration=0.0, follow_id=follow_id)
    print(info)
    time.sleep(2.0)
    return 0


if __name__ == "__main__":
    sys.exit(main())