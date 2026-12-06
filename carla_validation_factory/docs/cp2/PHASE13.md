# CP2 Phase 13 · Counterexample minimization

**Engineering result.** The offline reducer and bundle verifier passed on an analytic lead-braking fixture with known removable context. The target was same-lane rear contact between `ego` and `lead_0`. The fixture intentionally reports roadside contact if the retained cue is removed, which exercises rejection of a different failure mechanism.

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

## Repeat the engineering check

From the repository root in PowerShell:

```powershell
.\.venv-cp2\Scripts\python.exe carla_validation_factory/scripts/run_cp2_minimization_fixture.py
```

Verify a saved bundle by passing its JSON path to the same command with `--verify`. The verifier checks bundle integrity, case identities, call and cache accounting, predicate outcomes, final confirmation, and the evidence supporting any structural minimality claim.

## Formal E5 acceptance

The analytic fixture is an offline correctness check. Phase 12 has no eligible discovered failure with five complete confirmations of the same mechanism. Formal E5 requires such source cases and a live CARLA adapter that maps validated optional context and parameter changes to executable scenarios and binds each oracle observation to its run evidence. Live original/reduced pairs and matching chase videos remain pending. [E5 protocol](EXPERIMENTS.md#8-e5-counterexample-minimization)

The Phase 12 source audit found **0 of 2** cases with complete collision confirmation evidence. Lead braking and crossing traffic each completed five repetitions, and all ten had inconclusive collision evidence. A passing fixture-timing result does not establish positive collision mechanism agreement.

To repeat the offline evidence precheck from the repository root:

```powershell
.\.venv-cp2\Scripts\python.exe carla_validation_factory/scripts/audit_cp2_minimization_sources.py
```

The command returns a nonzero exit code if no saved case passes the precheck. Candidates that pass still require selection under the formal E4 and E5 protocols.
