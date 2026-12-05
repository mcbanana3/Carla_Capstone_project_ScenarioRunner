"""Validate and identify CP2 lead-braking specifications before map resolution."""

import hashlib
import json
import math
import re


SCHEMA = "carla_validation_factory/scenario/v2"


class InvalidScenario(ValueError):
    """The proposed configuration violates the scenario contract."""


def _fields(value, names, label):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        raise InvalidScenario(f"{label} has missing or unknown fields")


def _label(value, name):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise InvalidScenario(f"{name} must be a nonempty, trimmed string")


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise InvalidScenario(f"{name} must be an integer in [{low}, {high}]")


def _number(value, low, high, name):
    if type(value) not in (float, int) or not low <= value <= high or not math.isfinite(value):
        raise InvalidScenario(f"{name} must be finite and in [{low}, {high}]")
    return float(value) or 0.0


def _digest(value):
    encoded = json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def validate_lead_brake(payload):
    """Return a normalized copy. Route feasibility is checked by the executor."""
    _fields(payload, "schema family domain_version map route_key ego actors events simulation "
                     "execution_seed termination_policy", "scenario")
    if payload["schema"] != SCHEMA or payload["family"] != "lead_brake":
        raise InvalidScenario("expected a v2 lead_brake scenario")
    for name in ("domain_version", "map", "route_key"):
        _label(payload[name], name)
    if payload["termination_policy"] not in ("fixed_horizon_v1", "declared_early_stop_v1"):
        raise InvalidScenario("unsupported termination policy")
    _integer(payload["execution_seed"], 0, 2**32 - 1, "execution_seed")

    simulation = payload["simulation"]
    _fields(simulation, "fixed_delta_seconds horizon_ticks settling_ticks", "simulation")
    horizon = simulation["horizon_ticks"]
    _integer(horizon, 1, 2**31 - 1, "horizon_ticks")
    _integer(simulation["settling_ticks"], 0, 2**31 - 1, "settling_ticks")
    dt = _number(simulation["fixed_delta_seconds"], 0, 0.1, "fixed_delta_seconds")
    if dt == 0:
        raise InvalidScenario("fixed_delta_seconds must be positive")

    ego = payload["ego"]
    _fields(ego, "role blueprint controller target_speed_mps", "ego")
    if ego["role"] != "ego":
        raise InvalidScenario("ego role must be ego")
    for name in ("blueprint", "controller"):
        _label(ego[name], name)
    ego_speed = _number(ego["target_speed_mps"], 6, 14, "ego target_speed_mps")

    actors, events = payload["actors"], payload["events"]
    if not isinstance(actors, list) or len(actors) != 1:
        raise InvalidScenario("the lead-braking foundation requires one lead actor")
    if not isinstance(events, list) or len(events) != 1:
        raise InvalidScenario("the lead-braking foundation requires one brake event")
    lead, event = actors[0], events[0]
    _fields(lead, "role required target_speed_mps initial_bumper_gap_m", "lead actor")
    if lead["role"] != "lead_0" or lead["required"] is not True:
        raise InvalidScenario("lead_0 must be present and required")
    lead_speed = _number(lead["target_speed_mps"], 4, 12, "lead target_speed_mps")
    gap = _number(lead["initial_bumper_gap_m"], 8, 40, "initial_bumper_gap_m")
    _fields(event, "event_id actor_role trigger_tick brake", "brake event")
    _label(event["event_id"], "event_id")
    if event["actor_role"] != lead["role"]:
        raise InvalidScenario("brake event must target lead_0")
    _integer(event["trigger_tick"], 0, horizon - 1, "trigger_tick")
    _number(event["trigger_tick"] * dt, 2, 6, "resolved brake trigger seconds")
    brake = _number(event["brake"], 0.3, 1, "brake")
    return {
        **payload,
        "simulation": {**simulation, "fixed_delta_seconds": dt},
        "ego": {**ego, "target_speed_mps": ego_speed},
        "actors": [{**lead, "target_speed_mps": lead_speed, "initial_bumper_gap_m": gap}],
        "events": [{**event, "brake": brake}],
    }


def scenario_id(payload):
    normalized = validate_lead_brake(payload)
    del normalized["execution_seed"]
    return _digest(normalized)


def case_id(payload, environment_hash, control_policy_hash):
    for digest in (environment_hash, control_policy_hash):
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise InvalidScenario("case identities require lowercase SHA-256 digests")
    return _digest({
        "scenario_id": scenario_id(payload),
        "execution_seed": payload["execution_seed"],
        "environment_hash": environment_hash,
        "control_policy_hash": control_policy_hash,
    })
