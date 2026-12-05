"""Phase 11 campaign accounting with a durable append-only SQLite ledger."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import json
import math
import sqlite3
import time

from src.execution.lifecycle import RunStatus
from src.generation.search import FAMILIES, POLICY, Parent, propose


RETRYABLE = {RunStatus.SPAWN_ERROR, RunStatus.SENSOR_ERROR, RunStatus.SERVER_ERROR,
             RunStatus.TIMEOUT, RunStatus.INTERRUPTED}
COMPLETE = {RunStatus.COMPLETED_HORIZON, RunStatus.COMPLETED_ROUTE, RunStatus.COMPLETED_EVENT}
REJECTED = {RunStatus.INVALID_SPEC, RunStatus.DUPLICATE}


@dataclass(frozen=True)
class CampaignSpec:
    master_seed: int
    method: str
    crossing_candidates: tuple[int, ...]
    slots: int
    retry_budget: int
    timeout_s: float
    wall_budget_s: float
    protocol_id: str

    def __post_init__(self):
        if type(self.slots) is not int or self.slots < 10 or self.slots % 2:
            raise ValueError("slots must be even and include all ten initial proposals")
        if type(self.retry_budget) is not int or not 0 <= self.retry_budget <= self.slots // 10:
            raise ValueError("retry budget must be at most 10% of planned slots")
        for limit in (self.timeout_s, self.wall_budget_s):
            if not math.isfinite(limit) or limit <= 0:
                raise ValueError("time budgets must be finite and positive")
        if not isinstance(self.protocol_id, str) or not self.protocol_id.strip():
            raise ValueError("a protocol identifier is required")
        for ordinal in (0, 1):
            propose(self.master_seed, ordinal, self.method,
                    crossing_candidates=self.crossing_candidates)
        object.__setattr__(self, "crossing_candidates", tuple(sorted(set(self.crossing_candidates))))


@dataclass(frozen=True)
class AttemptResult:
    status: RunStatus
    reason: str
    ticks: int | None = None
    storage_bytes: int | None = None
    evidence_complete: bool = False
    artifact_path: str | None = None
    evidence_sha256: str | None = None
    failure_signature: str | None = None
    input_cells: tuple[str, ...] = ()
    behavior_cells: tuple[str, ...] = ()

    def __post_init__(self):
        if self.status not in COMPLETE | RETRYABLE | {RunStatus.INVALID_SPEC} or not self.reason:
            raise ValueError("an attempt needs a simulator status and reason")
        for count in (self.ticks, self.storage_bytes):
            if count is not None and (type(count) is not int or count < 0):
                raise ValueError("resource counts must be nonnegative integers or unknown")
        if self.evidence_complete:
            digest = self.evidence_sha256 or ""
            if (self.status not in COMPLETE or not self.artifact_path or len(digest) != 64
                    or any(char not in "0123456789abcdef" for char in digest)):
                raise ValueError("complete evidence requires a completed run and a hash-bound artifact")
        elif self.failure_signature or self.input_cells or self.behavior_cells:
            raise ValueError("incomplete evidence cannot contribute coverage or signatures")


class CampaignLedger:
    """Each committed event is an atomic checkpoint for deterministic replay."""

    def __init__(self, path, spec):
        self.spec = spec
        self.db = sqlite3.connect(path)
        try:
            with self.db:
                self.db.execute("CREATE TABLE IF NOT EXISTS events "
                                "(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, record TEXT NOT NULL)")
                self.db.execute("CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON events "
                                "BEGIN SELECT RAISE(ABORT, 'append-only ledger'); END")
                self.db.execute("CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON events "
                                "BEGIN SELECT RAISE(ABORT, 'append-only ledger'); END")
                config = json.dumps({"schema": 1, "search_policy": POLICY, **asdict(spec)},
                                    sort_keys=True, allow_nan=False)
                self.db.execute("INSERT OR IGNORE INTO events VALUES (1, 'campaign', ?)", (config,))
                if self.db.execute("SELECT record FROM events WHERE id = 1").fetchone()[0] != config:
                    raise ValueError("campaign specification differs from the stored specification")
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def events(self):
        return [(kind, json.loads(record)) for kind, record in
                self.db.execute("SELECT kind, record FROM events ORDER BY id")]

    def _append(self, version, kind, record):
        with self.db:
            self.db.execute("INSERT INTO events VALUES (?, ?, ?)",
                            (version + 1, kind, json.dumps(record, sort_keys=True, allow_nan=False)))

    def run(self, identify, execute, *, recover_interrupted=False):
        """Advance serially using a case-ID resolver and a deadline-aware executor.

        execute(proposal_record, call_record) must enforce call_record['timeout_s']
        and return AttemptResult after its simulator worker has stopped. Enable
        recovery only after confirming the previous worker has terminated.
        """
        recovering = recover_interrupted
        while True:
            events = self.events()
            state = _CampaignState(events)
            if state.stopped:
                return state.summary()
            if state.active is not None:
                if not recovering:
                    raise RuntimeError("campaign has an open call; verify worker exit before recovering")
                recovering = False
                self._finish(len(events), state.active,
                             AttemptResult(RunStatus.INTERRUPTED, "worker exited before result commit"),
                             state)
                continue
            recovering = False
            if state.wall_s >= self.spec.wall_budget_s or state.finished >= self.spec.slots:
                self._append(len(events), "stop", {
                    "reason": "slot_budget" if state.finished >= self.spec.slots else "wall_budget",
                })
                continue
            if state.proposal is None:
                family = FAMILIES[state.finished % len(FAMILIES)]
                proposal = propose(self.spec.master_seed, state.finished, self.spec.method,
                                   crossing_candidates=self.spec.crossing_candidates,
                                   parents=state.parents, input_visits=state.inputs[family],
                                   behavior_visits=state.behaviors[family])
                record = proposal.record()
                case_id = rejection = None
                if proposal.validation_error:
                    rejection = RunStatus.INVALID_SPEC
                else:
                    try:
                        case_id = identify(proposal)
                    except ValueError as error:
                        rejection = RunStatus.INVALID_SPEC
                        record["validation_error"] = str(error)
                    else:
                        if not isinstance(case_id, str) or not case_id:
                            raise ValueError("case resolver must return a nonempty identity")
                        if case_id in state.seen:
                            rejection = RunStatus.DUPLICATE
                self._append(len(events), "proposal", {
                    **record, "case_id": case_id, "rejection": rejection,
                })
                continue
            retry_of = state.failed_call
            timeout = min(self.spec.timeout_s, self.spec.wall_budget_s - state.wall_s)
            call = {"call_id": state.calls + 1, "ordinal": state.proposal["ordinal"],
                    "retry_of": retry_of, "timeout_s": timeout, "started_at": time.time()}
            self._append(len(events), "call", call)
            started = time.monotonic()
            try:
                result = execute(state.proposal, call)
            except TimeoutError as error:
                result = AttemptResult(RunStatus.TIMEOUT, str(error) or "executor deadline exceeded")
            self._finish(len(events) + 1, call, result, state,
                         elapsed=time.monotonic() - started)

    def _finish(self, version, call, result, state, *, elapsed=None):
        wall_s = max(0.0, time.time() - call["started_at"]) if elapsed is None else elapsed
        retry = (result.status in RETRYABLE and call["retry_of"] is None
                 and state.retries < self.spec.retry_budget
                 and state.wall_s + wall_s < self.spec.wall_budget_s)
        family = FAMILIES[call["ordinal"] % len(FAMILIES)]
        inputs = sorted(set(result.input_cells) - state.inputs[family].keys())
        behaviors = sorted(set(result.behavior_cells) - state.behaviors[family].keys())
        self._append(version, "result", {
            **asdict(result), "call_id": call["call_id"], "wall_s": wall_s, "retry": retry,
            "new_input_cells": inputs, "new_behavior_cells": behaviors,
        })


class _CampaignState:
    def __init__(self, events):
        self.active = self.proposal = self.failed_call = None
        self.proposed = self.finished = self.calls = self.retries = self.ticks = self.storage = 0
        self.unknown_ticks = self.unknown_storage = 0
        self.complete_evidence = 0
        self.signatures = set()
        self.wall_s = 0.0
        self.stopped = None
        self.statuses = Counter()
        self.inputs, self.behaviors = defaultdict(Counter), defaultdict(Counter)
        self.parents, self.seen = [], set()
        for kind, row in events[1:]:
            if kind == "proposal":
                self.proposed += 1
                if row["rejection"]:
                    self.statuses[row["rejection"]] += 1
                    self.finished += 1
                else:
                    self.proposal = row
                    self.seen.add(row["case_id"])
            elif kind == "call":
                self.active = row
                self.calls += 1
                self.retries += row["retry_of"] is not None
            elif kind == "result":
                self._result(row)
            elif kind == "stop":
                self.stopped = row["reason"]

    def _result(self, row):
        self.active = None
        self.wall_s += row["wall_s"]
        self.ticks += row["ticks"] or 0
        self.storage += row["storage_bytes"] or 0
        self.unknown_ticks += row["ticks"] is None
        self.unknown_storage += row["storage_bytes"] is None
        self.complete_evidence += row["evidence_complete"]
        if row["failure_signature"]:
            self.signatures.add(row["failure_signature"])
        self.statuses[row["status"]] += 1
        proposal = self.proposal
        input_cells = frozenset(row["input_cells"])
        behavior_cells = frozenset(row["behavior_cells"])
        family = proposal["family"]
        if row["new_input_cells"] or row["new_behavior_cells"]:
            self.parents.append(Parent(proposal["case_id"], family, proposal["parameters"],
                                       input_cells, behavior_cells))
        self.inputs[family].update(input_cells)
        self.behaviors[family].update(behavior_cells)
        if row["retry"]:
            self.failed_call = row["call_id"]
        else:
            self.failed_call = self.proposal = None
            self.finished += 1

    def summary(self):
        return {"stop_reason": self.stopped, "proposed_slots": self.proposed,
                "finished_slots": self.finished,
                "simulator_calls": self.calls, "retry_calls": self.retries,
                "statuses": dict(self.statuses), "known_ticks": self.ticks,
                "known_storage_bytes": self.storage, "unknown_tick_calls": self.unknown_ticks,
                "unknown_storage_calls": self.unknown_storage, "call_wall_s": self.wall_s,
                "complete_evidence_calls": self.complete_evidence,
                "coverage": {family: {"input_cells": sorted(self.inputs[family]),
                                      "behavior_cells": sorted(self.behaviors[family])}
                             for family in FAMILIES},
                "distinct_collision_signatures": sorted(self.signatures)}
