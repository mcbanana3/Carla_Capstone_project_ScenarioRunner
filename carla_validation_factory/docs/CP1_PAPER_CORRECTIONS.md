# CP1 paper corrections

These corrections apply to the supplied five-page paper, "Deterministic Scenario
Recording, Replay and Evidence Provenance for CARLA ScenarioRunner". The original
PDF is preserved. The accompanying PDF addendum records the corrected claims;
it is not a silently rewritten version of the submitted paper.

## Reproducibility wording

Replace claims of bit-identical runs with:

> In E1, 18 of 20 candidate runs had identical recorded vehicle-state values at
> the stored precision. Absolute simulator frame identifiers differed, so the
> telemetry CSV files were not byte-identical. The other two runs exceeded the
> 0.50 m position tolerance, reaching approximately 0.8794 m. All candidates
> remained within 1.0 m per-step position tolerance; this position-only sweep is
> distinct from the combined position, yaw and speed PASS criterion.

Telemetry is rounded to four decimal places before persistence. Zero measured
error is not evidence of bitwise identity of the simulator's internal state.

## Warm-up and cause

Replace Figure 2's caption with:

> Per-tick E1 position error for a representative matching-state trial and a
> divergent trial. The vertical line marks the 20-tick warm-up cutoff. The
> divergent trial peaks at zero-based tick index 247 (12.4 s), after warm-up.

Replace references to a demonstrated physics-initialization transient with
"repeatable divergence of unresolved cause". Initialization sensitivity is a
hypothesis, not a causal conclusion supported by these measurements.

## Timing

For the saved 300-row trace, use simulation timestamps t_i = (i + 1) delta_t for
i = 0,...,299. The first and last samples occur at 0.05 s and 15.0 s. The episode
lasts 15 s; 14.95 s is the interval between the first and last recorded samples.

## Architecture and provenance

Use "CARLA-based CP1 prototype with a separate ScenarioRunner 0.9.16 checkout"
when describing the implementation. The custom executor calls the CARLA Python
API directly; it does not currently execute through ScenarioRunner's scenario
manager. Its commit is captured in provenance.

Use "custom JSON provenance inspired by W3C PROV" rather than implying a formal
PROV-DM serialization. A self-hash detects divergence from a stored digest;
without a trusted external digest or signature, it does not prove authorship or
prevent an adversary from replacing the data and recomputing all hashes.

The original evidence inventories cover telemetry, metadata and native recording.
The closure revision additionally persists `oracle_inputs.json` and hashes it and
`oracle.json` before building the manifest. Describe that enhancement as a later
software revision; do not attribute it to the September experiment artifacts.

## Verification and detector scope

Call E1 "re-execution verification". Native CARLA recorder replay is a separate
visualization capability and is not the source of E1 comparison telemetry.

Describe off-road detection as a threshold on distance to a driving-lane waypoint,
not a geometric road-boundary test. The nominal six-second run does not span the
configured stuck detector's complete observation horizon. Near-miss detection is
unit-tested but inactive without other-actor traces. Raw collision callback
counts are contact counts, not independent crash counts.

## Corrected conclusion

> CP1 establishes controlled execution, synchronized evidence capture, custom
> provenance, tolerance-based re-execution verification and independent failure
> classification for a fixed-control, single-vehicle CARLA experiment. Archived
> E1 results show high but imperfect reproducibility at the recorded precision.
> The closure revision strengthens incomplete-evidence handling and saves the
> inputs required for offline oracle rejudgment. Coverage-guided generation and
> counterexample minimization remain CP2 work. A fresh live acceptance run of
> the revised capture pipeline is required before claiming that revision has
> been validated in the simulator.
