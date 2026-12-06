# CP2 Phase 13 · Counterexample minimization

**Engineering closeout · 6 December 2026 (IST).** Phase 13 completed the offline reducer checks and a confirmed live CARLA horizon reduction. Formal discovery-based E5 remains open.

| Evidence | Verified result |
|---|---|
| Offline reduction | 100 to 38 ticks, optional actors 2 to 0, optional events 3 to 1, and 5/5 final target checks passed |
| Live source controls | 5/5 expected contacts and 5/5 separation controls passed |
| Live horizon reduction | 120 to 91 ticks, a 24.2% reduction. Mechanism retained in 3/3 candidate runs and 5/5 fresh final runs. |
| Regression suite | 96 offline tests passed |

## Measured fixture results

| Measurement | Source | Confirmed reduced fixture |
|---|---:|---:|
| Required actors | 2 | 2 |
| Optional actors | 2 | 0 |
| Optional events | 3 | 1 |
| Horizon | 100 ticks | 38 ticks |
| Normalized parameter distance from nominal | 0.9333 | 0.3333 |
| Closing speed | 8.00 m/s | 8.00 m/s |
| Marker offset | 3.00 m | 0.00 m |

The contact stayed at tick 30, with eight ticks retained afterward. The reducer made 35 fixture-evaluator calls, including five fresh final checks, and reused recorded evidence on three attempts. All five final checks preserved the target. The remaining structural removal was tested and changed the mechanism, so this fixture met the structural 1-minimality check. The horizon and numeric reductions were bounded trials. All 96 offline tests passed.

The [verified fixture bundle](../../results/cp2/phase13/run_20261206_105159_905906/fixture_minimization.json) records original and retained cases, complexity vectors, attempts, evaluator calls, cache links and the independent final confirmation. The five source confirmations are input evidence and are counted separately from the reduction calls.

The analytic fixture represents same-lane rear contact between `ego` and `lead_0`. Removing the retained cue changes its mechanism to roadside contact. An [independent fixture rerun](../../results/cp2/phase13/run_20261206_105404_426412/fixture_minimization.json) reproduced the same reduction with 35 evaluations and five successful final checks.

## Repeat the engineering check

From the repository root in PowerShell:

```powershell
.\.venv-cp2\Scripts\python.exe carla_validation_factory/scripts/run_cp2_minimization_fixture.py
```

Verify a saved bundle by passing its JSON path to the same command with `--verify`. The verifier checks bundle integrity, case identities, call and cache accounting, predicate outcomes, final confirmation, and the evidence supporting any structural minimality claim.

## Live collision fixture data

Five fresh CARLA 0.9.16 contact trials on Town01 reproduced the same rear contact between the ego and the braked target. In every trial, both sensors agreed on 13 contact frames at relative ticks 71–83, with a minimum measured gap of 0.00 m. Five paired separation controls reported no callbacks and a 15.0983 m minimum gap. All ten traces contain 121 measured snapshots. Offline rejudgment reproduced all ten outcomes, and the ten evidence hashes and two chase video hashes matched the summary.

- [Run summary and evidence hashes](../../results/cp2/phase13/collision_fixture/run_20261206_121125_469737/summary.json)
- [Contact chase video](../../results/cp2/phase13/collision_fixture/run_20261206_121125_469737/contact_01/chase.mp4)
- [Separation chase video](../../results/cp2/phase13/collision_fixture/run_20261206_121125_469737/separation_01/chase.mp4)

These deliberately constructed controls provide live engineering evidence and serve as the source for the live horizon-reduction fixture below.

## Live horizon reduction

From the repository root, with CARLA 0.9.16 running on port 2000, run the live fixture serially:

```powershell
$base = "carla_validation_factory/results/cp2"
.\.venv-cp2\Scripts\python.exe carla_validation_factory/scripts/run_cp2_live_minimization_fixture.py `
    --source-summary "$base/phase13/collision_fixture/run_20261206_121125_469737/summary.json" `
    --route "$base/phase8/run_20261205_182416_687816/route.json"
```

The adapter changes the measurement horizon while holding the scenario, route, actors, seed, and callback collection policy fixed. The candidate must support the same rear contact through bilateral positive-impulse callbacks near the recorded vehicle geometry, with at least eight measured ticks after the last bilateral contact. Eight additional ticks are reserved separately for draining callbacks. Exact agreement with source contact ticks is recorded as a timing diagnostic. Each candidate needs three fresh successful trials before acceptance and five more for final confirmation. The bundle links each call to its simulator evidence and chase video hash.

**Result.** The live engineering fixture achieved `CONFIRMED_REDUCTION` from tick 120 to tick 91, a 24.2% horizon reduction. The candidate passed 3/3 trials and 5/5 fresh final trials. Both sensors matched on all 13 contact frames, ticks 71–83, in every one of these eight calls. The first engineering attempt used exact frame agreement as part of its predicate and was unresolved when two final trials started bilateral capture at tick 72. That attempt remains recorded. The second attempt evaluated mechanism retention and reported exact timing separately. All 13 source and successful-run evidence hashes and all nine associated video hashes matched.

| Live measurement | Original contact fixture | Confirmed reduced fixture |
|---|---:|---:|
| Fixed timestep | 0.05 s | 0.05 s |
| Execution seed | 42 | 42 |
| Last measured tick | 120 | 91 |
| Measured duration | 6.00 s | 4.55 s |
| Snapshots including tick zero | 121 | 92 |
| Bilateral contact window | Ticks 71–83 | Ticks 71–83 |
| Post-contact measurement ticks | 37 | 8 |
| Separate collision callback drain | 8 ticks | 8 ticks |

Only the measurement horizon was reduced in the live fixture. The two vehicles and their controls remained fixed.

- [Confirmed live reduction bundle](../../results/cp2/phase13/live_minimization_fixture/run_20261206_121815_900874/live_fixture_minimization.json)
- [Earlier exact-timing attempt](../../results/cp2/phase13/live_minimization_fixture/run_20261206_121638_054942/live_fixture_minimization.json)
- [Original chase video](../../results/cp2/phase13/collision_fixture/run_20261206_121125_469737/contact_01/chase.mp4) · [Reduced chase video](../../results/cp2/phase13/live_minimization_fixture/run_20261206_121815_900874/call_08/run_20261206_121917_046064/contact_01/chase.mp4)

## Formal E5 acceptance

Phase 12 has no eligible discovered failure with five complete confirmations of the same mechanism. The live engineering adapter above supports horizon reduction for the labeled contact fixture. Formal E5 requires eligible discovery cases and an adapter for their executable scenario parameters and evidence. [E5 protocol](EXPERIMENTS.md#8-e5-counterexample-minimization)

The Phase 12 source audit found **0 of 2** cases with complete collision confirmation evidence. Lead braking and crossing traffic each completed five repetitions, and all ten had inconclusive collision evidence. A passing fixture-timing result does not establish positive collision mechanism agreement.

To repeat the offline evidence precheck from the repository root:

```powershell
.\.venv-cp2\Scripts\python.exe carla_validation_factory/scripts/audit_cp2_minimization_sources.py
```

The command returns a nonzero exit code if no saved case passes the precheck. Candidates that pass still require selection under the formal E4 and E5 protocols.
