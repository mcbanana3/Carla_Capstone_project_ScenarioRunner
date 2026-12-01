"""Thin wrapper around CARLA's built-in recorder.

CARLA's recorder writes a binary .log server-side that can later be
replayed frame-by-frame. We always pass an ABSOLUTE path so the file
lands in our run folder regardless of the server's working directory.
"""
from __future__ import annotations

import os


class CarlaRecorder:
    def __init__(self, client, abs_log_path: str):
        self.client = client
        self.abs_log_path = os.path.abspath(abs_log_path)
        self._started = False

    def start(self) -> None:
        # additional_data=True records extra info (useful for analysis/replay)
        self.client.start_recorder(self.abs_log_path, True)
        self._started = True

    def stop(self) -> None:
        if self._started:
            self.client.stop_recorder()
            self._started = False

    def exists(self) -> bool:
        return os.path.isfile(self.abs_log_path)