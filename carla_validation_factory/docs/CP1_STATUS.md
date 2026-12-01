# CP1 completion status

As of 1 December 2026, the CP1 implementation and archived-evidence audit are
complete. The software is ready to freeze for the CP1 scope. Final live acceptance
of the modified capture pipeline remains pending a running CARLA 0.9.16 server.
The available machine has a working Python 3.10 environment and CARLA client,
but no server was listening on port 2000 during verification.

## Completed scope

| Capability | Evidence |
| --- | --- |
| Fixed-step execution and telemetry | Original recorded runs; current source and regression tests |
| Native recording | Existing recordings match archived digests; replay is not revalidated by the offline audit |
| Hashing and provenance | Nine original hash inventories and six manifests verify |
| Reproducibility | Original E1 recomputes to 18 PASS and 2 FAIL; both saved baseline summaries match recomputation |
| Independent oracle | Valid/invalid/missing evidence handling, four detectors, persisted-input roundtrip and tamper detection tests |
| Consolidated baseline | End-to-end orchestration with a fake simulator verifies artifact bindings and all three replica reports |
| Setup | New `.venv-cp1`, matching CARLA 0.9.16 client, dependency checks and exact package lock |
| Research wording | Corrections document and PDF addendum accompany the unchanged original paper |

## Corrections completed

- Reject incomplete traces, bad timestamps, nonfinite values and invalid warm-up.
- Use full-precision errors for verdicts, avoiding false PASS from rounded metrics.
- Reject empty oracle evidence and mark missing evidence inconclusive.
- Save raw oracle inputs before evaluation and bind the verdict into reference hashes.
- Verify the manifest self-hash rather than checking that a hash string exists.
- Persist and bind individual replica reports into the baseline.
- Return a failing exit code when the nominal baseline does not satisfy its checks.
- Prevent reuse of an existing run directory and use UTC IDs with microseconds.
- Use data-derived plot counts, warm-up cutoff and tolerance labels.
- Document the lane-distance proxy, short stuck horizon and inactive near-miss detector.

## Archived result interpretation

E1 has 18 matching vehicle-state traces at stored precision and two divergent
trials. None of the 20 CSV files is byte-identical to the reference because frame
identifiers differ. The divergent trials peak at zero-based index 247, simulation
time 12.4 seconds, with a position error of approximately 0.8794 m. The peak is
after the 20-tick warm-up cutoff. The cause has not been established. The final
position error is approximately 0.0054 m.

The legacy file `results/phase5/oracle_Pass_nominal.json` contains a FAIL verdict.
Use the verdict inside the JSON, not the filename. The actual nominal evidence
is `data/run_20260927_154321/oracle.json` (also reproduced by the 160327 run).
Original files have not been renamed or rewritten.

## Final live acceptance

On a dedicated CARLA 0.9.16 server, run the README's live baseline command and
then `verify_run.py` on its new reference folder and `verify_baseline.py` on the
whole baseline folder. Accept the new baseline only when all commands exit zero.
Demonstrate native recording replay separately.
The modified pipeline is covered by offline integration tests, but that does not
establish simulator behaviour or callback timing. No new live results are claimed.

The original archived runs do not contain per-tick raw road distances. These
missing data cannot be reconstructed honestly and are not backfilled. New runs
write the complete input evidence. The CP1 audit report records this distinction.

## CP2 boundary

Coverage metrics, parameterized multi-actor exploration, a random-testing
comparison, coverage-guided generation and counterexample minimization are CP2.
They do not block the CP1 software freeze and are not presented as implemented.
