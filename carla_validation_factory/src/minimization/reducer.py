"""Budgeted counterexample reduction with an injected execution and oracle adapter."""

from copy import deepcopy
from hashlib import sha256
import json
import math
from time import monotonic


STRUCTURAL_FIELDS = ("optional_actors", "optional_events")
FINAL_REPEATS = 5
TRIAL_REPEATS = 3


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode()).hexdigest()


def verdict(target, observation, horizon, buffer_ticks):
    if observation.get("evidence_status") != "COMPLETE":
        return "UNRESOLVED"
    matching = [event for event in observation["events"] if event["signature"] == target]
    if any(0 <= event["tick"] and event["tick"] + buffer_ticks <= horizon for event in matching):
        return "PRESERVED"
    return "CHANGED"


def _complexity(case, domains):
    distance = sum(abs(case["parameters"][name] - center) / (high - low)
                   for name, (low, high, center) in domains.items())
    return [len(case["optional_actors"]), len(case["optional_events"]),
            case["horizon_ticks"], round(distance, 12)]


def _repetition_outcome(outcomes, required):
    if len(outcomes) != required or len(set(outcomes)) != 1:
        return "UNRESOLVED"
    return outcomes[0]


def minimize(source, target, source_observations, execute, validate, *, domains,
             buffer_ticks, minimum_horizon, call_budget=100, wall_seconds=300):
    """Run an engineering or empirical reduction using a deadline-aware adapter.

    The adapter receives an independent case copy and the remaining wall time.
    Each result records its complete observation or unresolved failure. Only
    the final check bypasses the within-run cache.
    """
    if (type(call_budget) is not int or not FINAL_REPEATS <= call_budget <= 100
            or not math.isfinite(wall_seconds) or wall_seconds <= 0
            or type(buffer_ticks) is not int or buffer_ticks < 0
            or type(minimum_horizon) is not int or not 1 <= minimum_horizon <= source["horizon_ticks"]):
        raise ValueError("invalid reduction budget or horizon bounds")
    if (not isinstance(target, dict) or set(target) != {"family", "category", "roles", "mechanism"}
            or target["family"] != source["family"] or not target["category"] or not target["mechanism"]
            or len(target["roles"]) < 2 or sorted(set(target["roles"])) != target["roles"]):
        raise ValueError("target must bind family, category, ordered semantic roles and mechanism")
    for name, (low, high, center) in domains.items():
        current = source["parameters"][name]
        if (not all(math.isfinite(x) for x in (low, high, center, current))
                or not low <= center <= high or not low <= current <= high or low >= high):
            raise ValueError(f"invalid numeric domain: {name}")
    if not validate(source):
        raise ValueError("source case is outside its execution domain")
    for field in STRUCTURAL_FIELDS:
        if len(set(source[field])) != len(source[field]):
            raise ValueError(f"duplicate optional identifiers: {field}")
    if len(source_observations) != FINAL_REPEATS or any(
        verdict(target, row, source["horizon_ticks"], buffer_ticks) != "PRESERVED"
        for row in source_observations
    ):
        raise ValueError("source requires five complete confirmations of the target mechanism")

    best = deepcopy(source)
    cache, attempts, calls = {}, [], []
    deadline = monotonic() + wall_seconds
    trial_limit = call_budget - FINAL_REPEATS
    limited = False

    def assess(case, operation, *, final=False):
        nonlocal limited
        key = digest(case)
        repeats = FINAL_REPEATS if final else TRIAL_REPEATS
        limit = call_budget if final else trial_limit
        row = {"case": deepcopy(case), "case_sha256": key, "operation": operation,
               "complexity": _complexity(case, domains), "call_ids": [], "cached": False,
               "final": final}
        attempts.append(row)
        if not validate(case):
            row["outcome"] = "INVALID"
        elif not final and key in cache:
            row["outcome"], row["call_ids"] = cache[key]
            row["cached"] = True
        elif len(calls) + repeats > limit or monotonic() >= deadline:
            limited = True
            row["outcome"] = "BUDGET_LIMIT"
        else:
            outcomes = []
            for _ in range(repeats):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    limited = True
                    break
                started = monotonic()
                try:
                    observation = execute(deepcopy(case), remaining)
                except (OSError, TimeoutError) as error:
                    observation = {"evidence_status": "UNRESOLVED", "reason": str(error)}
                outcome = verdict(target, observation, case["horizon_ticks"], buffer_ticks)
                call_id = len(calls) + 1
                calls.append({"id": call_id, "case_sha256": key, "observation": observation,
                              "outcome": outcome, "wall_seconds": monotonic() - started})
                row["call_ids"].append(call_id)
                outcomes.append(outcome)
            row["outcome"] = _repetition_outcome(outcomes, repeats)
            if not final and len(outcomes) == repeats:
                cache[key] = row["outcome"], list(row["call_ids"])
        return row["outcome"]

    for field in STRUCTURAL_FIELDS:
        partitions = 2
        while best[field] and not limited:
            items = best[field]
            width = math.ceil(len(items) / partitions)
            slices = [(start, min(start + width, len(items))) for start in range(0, len(items), width)]
            subsets = [items[start:end] for start, end in slices]
            complements = [items[:start] + items[end:] for start, end in slices]
            choices = dict.fromkeys(tuple(choice) for choice in [[], *subsets, *complements]
                                    if len(choice) < len(items))
            accepted = False
            for choice in choices:
                candidate = {**best, field: list(choice)}
                if assess(candidate, f"reduce {field}") == "PRESERVED":
                    best, accepted = candidate, True
                    break
                if limited:
                    break
            if accepted:
                partitions = max(2, partitions - 1)
            elif partitions < len(items):
                partitions = min(len(items), partitions * 2)
            else:
                break

    # Retest single removals after interactions between the two structural passes.
    while not limited:
        single_moves = [(field, best[field][:index] + best[field][index + 1:])
                        for field in STRUCTURAL_FIELDS for index in range(len(best[field]))]
        for field, remainder in single_moves:
            candidate = {**best, field: remainder}
            if assess(candidate, f"single removal from {field}") == "PRESERVED":
                best = candidate
                break
            if limited:
                break
        else:
            break

    source_event = min(event["tick"] for observation in source_observations
                       for event in observation["events"] if event["signature"] == target)
    horizon_floor = max(minimum_horizon, source_event + buffer_ticks)
    minimum_ticks = best["horizon_ticks"]
    for ticks in dict.fromkeys((horizon_floor, (horizon_floor + minimum_ticks) // 2,
                                minimum_ticks - 1)):
        if not limited and horizon_floor <= ticks < best["horizon_ticks"]:
            candidate = {**best, "horizon_ticks": ticks}
            if assess(candidate, "reduce horizon") == "PRESERVED":
                best = candidate

    for name, (_, _, center) in sorted(domains.items()):
        current = best["parameters"][name]
        for value in dict.fromkeys((center, (center + current) / 2)):
            if limited or abs(value - center) >= abs(best["parameters"][name] - center):
                continue
            candidate = {**best, "parameters": {**best["parameters"], name: value}}
            if assess(candidate, f"simplify {name}") == "PRESERVED":
                best = candidate

    # Certify only the final shape, including any accepted horizon/numeric changes.
    remaining_outcomes = []
    while not limited:
        remaining_outcomes = []
        for field in STRUCTURAL_FIELDS:
            for index in range(len(best[field])):
                candidate = {**best, field: best[field][:index] + best[field][index + 1:]}
                outcome = assess(candidate, f"final single removal from {field}")
                remaining_outcomes.append(outcome)
                if outcome == "PRESERVED":
                    best = candidate
                    break
                if limited:
                    break
            if limited or "PRESERVED" in remaining_outcomes:
                break
        if "PRESERVED" not in remaining_outcomes:
            break

    confirmed = assess(best, "fresh final confirmation", final=True) == "PRESERVED"
    result = {"schema": "cp2-minimization-v1", "source": deepcopy(source),
              "source_observations": deepcopy(source_observations), "target": deepcopy(target),
              "source_complexity": _complexity(source, domains), "retained_case": best,
              "retained_complexity": _complexity(best, domains),
              "call_budget": call_budget, "wall_budget_seconds": wall_seconds,
              "buffer_ticks": buffer_ticks, "minimum_horizon": minimum_horizon,
              "domains": {name: list(bounds) for name, bounds in domains.items()},
              "attempts": attempts, "calls": calls, "budget_limited": limited,
              "status": ("CONFIRMED_REDUCTION" if best != source else "CONFIRMED_ZERO_REDUCTION")
              if confirmed else "UNRESOLVED",
              "structural_one_minimal": confirmed and not limited
              and all(outcome in ("CHANGED", "INVALID") for outcome in remaining_outcomes)}
    return {**result, "bundle_sha256": digest(result)}


def verify_bundle(bundle):
    """Check identity links, recorded judgments, and fresh final confirmation."""
    payload = {name: value for name, value in bundle.items() if name != "bundle_sha256"}
    if digest(payload) != bundle["bundle_sha256"] or bundle["schema"] != "cp2-minimization-v1":
        raise ValueError("bundle integrity check failed")
    source, retained = bundle["source"], bundle["retained_case"]
    domains, target, buffer_ticks = bundle["domains"], bundle["target"], bundle["buffer_ticks"]
    if (_complexity(source, domains) != bundle["source_complexity"]
            or _complexity(retained, domains) != bundle["retained_complexity"]):
        raise ValueError("source or retained complexity differs")
    source_checks = bundle["source_observations"]
    if len(source_checks) != FINAL_REPEATS or any(
            verdict(target, row, source["horizon_ticks"], buffer_ticks) != "PRESERVED"
            for row in source_checks):
        raise ValueError("recorded source confirmations do not preserve the target")
    calls, attempts = bundle["calls"], bundle["attempts"]
    if len(calls) > bundle["call_budget"] or [row["id"] for row in calls] != list(range(1, len(calls) + 1)):
        raise ValueError("call count or ordering differs")
    consumed = []
    for attempt in attempts:
        case = attempt["case"]
        key = digest(case)
        if key != attempt["case_sha256"] or _complexity(case, domains) != attempt["complexity"]:
            raise ValueError("attempt case or complexity differs")
        ids = attempt["call_ids"]
        if any(type(call_id) is not int or not 1 <= call_id <= len(calls) for call_id in ids):
            raise ValueError("attempt references an invalid call")
        if attempt["cached"]:
            if not ids or any(call_id not in consumed for call_id in ids):
                raise ValueError("cache points to unavailable evidence")
        else:
            consumed.extend(ids)
        outcomes = []
        for call_id in ids:
            call = calls[call_id - 1]
            result = verdict(target, call["observation"], case["horizon_ticks"], buffer_ticks)
            if call["case_sha256"] != key or call["outcome"] != result:
                raise ValueError("call case or outcome differs")
            outcomes.append(result)
        required = FINAL_REPEATS if attempt["final"] else TRIAL_REPEATS
        if len(outcomes) > required:
            raise ValueError("too many repetitions for an attempt")
        if outcomes:
            expected = _repetition_outcome(outcomes, required)
            if attempt["outcome"] != expected:
                raise ValueError("attempt outcome differs")
        elif attempt["outcome"] not in ("INVALID", "BUDGET_LIMIT", "UNRESOLVED"):
            raise ValueError("attempt lacks required call evidence")
    if consumed != list(range(1, len(calls) + 1)):
        raise ValueError("calls are missing, duplicated, or out of order")
    final = attempts[-1]
    if sum(bool(attempt["final"]) for attempt in attempts) != 1 or not final["final"] or final["cached"]:
        raise ValueError("bundle lacks an independent final check")
    expected_status = (("CONFIRMED_REDUCTION" if retained != source else "CONFIRMED_ZERO_REDUCTION")
                       if final["outcome"] == "PRESERVED" else "UNRESOLVED")
    if final["case"] != retained or bundle["status"] != expected_status:
        raise ValueError("retained case or claimed confirmation differs")
    if bundle["structural_one_minimal"]:
        rejected = {row["case_sha256"] for row in attempts
                    if row["operation"].startswith("final single removal")
                    and row["outcome"] in ("INVALID", "CHANGED")}
        neighbors = {digest({**retained, field: retained[field][:i] + retained[field][i + 1:]})
                     for field in STRUCTURAL_FIELDS for i in range(len(retained[field]))}
        if expected_status == "UNRESOLVED" or bundle["budget_limited"] or not neighbors <= rejected:
            raise ValueError("structural minimality lacks tested neighbors")
    return True
