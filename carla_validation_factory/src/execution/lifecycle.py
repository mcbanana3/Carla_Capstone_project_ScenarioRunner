"""CP2 measurement completeness, independent of the safety oracle."""

from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class RunStatus(str, Enum):
    COMPLETED_HORIZON = "COMPLETED_HORIZON"
    COMPLETED_ROUTE = "COMPLETED_ROUTE"
    COMPLETED_EVENT = "COMPLETED_EVENT"
    INVALID_SPEC = "INVALID_SPEC"
    DUPLICATE = "DUPLICATE"
    SPAWN_ERROR = "SPAWN_ERROR"
    SENSOR_ERROR = "SENSOR_ERROR"
    TIMEOUT = "TIMEOUT"
    SERVER_ERROR = "SERVER_ERROR"
    INTERRUPTED = "INTERRUPTED"


@dataclass(frozen=True)
class Termination:
    status: RunStatus
    planned_ticks: int
    terminal_tick: int | None
    reason: str
    scenario_status: str
    sensors_complete: bool

    def evidence_complete(
        self,
        snapshot_ticks: Iterable[int],
        *,
        allow_early_stop: bool = False,
        terminal_condition_verified: bool = False,
    ) -> bool:
        """Require frame zero through the terminal snapshot, without gaps."""
        if (
            type(self.planned_ticks) is not int
            or type(self.terminal_tick) is not int
            or not 0 <= self.terminal_tick <= self.planned_ticks
            or self.planned_ticks < 1
            or self.sensors_complete is not True
            or not self.reason.strip()
            or not self.scenario_status.strip()
        ):
            return False
        if self.status == RunStatus.COMPLETED_HORIZON:
            if self.terminal_tick != self.planned_ticks:
                return False
        elif self.status in (RunStatus.COMPLETED_ROUTE, RunStatus.COMPLETED_EVENT):
            if not allow_early_stop or not terminal_condition_verified:
                return False
        else:
            return False
        count = 0
        for tick in snapshot_ticks:
            if type(tick) is not int or tick != count or tick > self.terminal_tick:
                return False
            count += 1
        return count == self.terminal_tick + 1
