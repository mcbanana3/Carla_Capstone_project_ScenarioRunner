"""Deterministic Phase 11 proposal generation for the engineering pilot."""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import random

from src.scenarios.spec import validate_lead_brake


POLICY = "cp2-search-pilot-v1"
FAMILIES = ("lead_brake", "crossing_traffic")
LEAD_FIELDS = (
    ("ego_speed_mps", 6.0, 14.0),
    ("lead_speed_mps", 4.0, 12.0),
    ("gap_m", 8.0, 40.0),
    ("trigger_tick", 40, 120),
    ("brake", 0.3, 1.0),
)


def _seed(master_seed, family, ordinal, stream):
    data = json.dumps([POLICY, master_seed, family, ordinal, stream], separators=(",", ":"))
    return int.from_bytes(sha256(data.encode()).digest()[:4], "big")


@dataclass(frozen=True)
class Parent:
    case_id: str
    family: str
    parameters: dict
    input_cells: frozenset
    behavior_cells: frozenset


@dataclass(frozen=True)
class Proposal:
    ordinal: int
    family: str
    method: str
    generation_seed: int
    execution_seed: int
    operator: str
    parent_case_id: str | None
    parameters: dict
    mutated_fields: tuple
    validation_error: str | None

    def record(self):
        return {"policy": POLICY, **asdict(self)}


def _rarity(cells, visits):
    return sum(1 / (1 + visits.get(cell, 0)) for cell in sorted(cells)) / max(1, len(cells))


def propose(master_seed, ordinal, method, *, crossing_candidates, parents=(),
            input_visits=None, behavior_visits=None):
    """Return one proposal, including invalid mutations, for a zero-based slot.

    Crossing candidates are caller-supplied, pre-screened survey indices.
    Corpus parents and visit counts must come from eligible same-campaign evidence.
    """
    if method not in ("random", "guided"):
        raise ValueError("unknown search method")
    if type(master_seed) is not int or type(ordinal) is not int or ordinal < 0:
        raise ValueError("expected an integer master seed and nonnegative integer ordinal")
    family = FAMILIES[ordinal % len(FAMILIES)]
    shared = ordinal < 10
    generation_seed = _seed(master_seed, family, ordinal, "initial" if shared else method)
    execution_seed = _seed(master_seed, family, ordinal, "execution")
    rng = random.Random(generation_seed)
    parent = None
    mutated = ()
    operator = "initial" if shared else "uniform"
    if family == "crossing_traffic":
        candidates = tuple(crossing_candidates)
        if not candidates or any(type(index) is not int or index < 0 for index in candidates):
            raise ValueError("crossing requires nonnegative surveyed candidate indices")
        categories = {"candidate_index": tuple(sorted(set(candidates))),
                      "variant": ("nominal", "tight")}
        numeric = {}
    else:
        categories = {}
        numeric = {name: (low, high) for name, low, high in LEAD_FIELDS}

    eligible = sorted((entry for entry in parents if entry.family == family),
                      key=lambda entry: entry.case_id)
    if not shared and method == "guided" and eligible and rng.random() >= 0.20:
        input_visits = input_visits or {}
        behavior_visits = behavior_visits or {}
        weights = [0.01 + 0.5 * _rarity(entry.input_cells, input_visits)
                   + 0.5 * _rarity(entry.behavior_cells, behavior_visits) for entry in eligible]
        parent = rng.choices(eligible, weights=weights)[0]
        parameters = dict(parent.parameters)
        if (set(parameters) != numeric.keys() | categories.keys()
                or any(not low <= parameters[name] <= high for name, (low, high) in numeric.items())
                or any(parameters[name] not in values for name, values in categories.items())):
            raise ValueError("corpus parent is outside the current family domain")
        active = list(numeric) + [name for name, values in categories.items() if len(values) > 1]
        mutated = tuple(rng.sample(active, min(len(active), 1 if rng.random() < 0.75 else 2)))
        for name in mutated:
            if name in categories:
                parameters[name] = rng.choice([value for value in categories[name]
                                               if value != parameters[name]])
            else:
                low, high = numeric[name]
                value = parameters[name] + rng.gauss(0, 0.15 * (high - low))
                parameters[name] = round(value) if name == "trigger_tick" else value
        operator = "mutate"
    else:
        parameters = {name: rng.choice(values) for name, values in categories.items()}
        for name, (low, high) in numeric.items():
            parameters[name] = rng.randint(low, high) if name == "trigger_tick" else rng.uniform(low, high)

    invalid = next((f"{name} outside pilot domain" for name, (low, high) in numeric.items()
                    if not low <= parameters[name] <= high), None)
    return Proposal(ordinal, family, method, generation_seed, execution_seed, operator,
                    parent.case_id if parent else None, parameters, mutated, invalid)


def resolve_lead_brake(proposal, template):
    """Apply sampled parameters to an existing v2 fixture and validate it."""
    if proposal.family != "lead_brake" or proposal.validation_error:
        raise ValueError("expected a valid lead-braking proposal")
    if template["simulation"]["fixed_delta_seconds"] != 0.05:
        raise ValueError("pilot trigger ticks require the 0.05 s fixture clock")
    values = proposal.parameters
    return validate_lead_brake({
        **template,
        "execution_seed": proposal.execution_seed,
        "ego": {**template["ego"], "target_speed_mps": values["ego_speed_mps"]},
        "actors": [{**template["actors"][0], "target_speed_mps": values["lead_speed_mps"],
                    "initial_bumper_gap_m": values["gap_m"]}],
        "events": [{**template["events"][0], "trigger_tick": values["trigger_tick"],
                    "brake": values["brake"]}],
    })
