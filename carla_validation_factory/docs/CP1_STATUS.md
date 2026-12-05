# CP1 completion status

The CP1 implementation and archived-evidence audit were complete on 1 December 2026. A fresh live baseline on 5 December 2026 verified the revised capture pipeline on CARLA 0.9.16. The nominal reference recorded zero observed collision callbacks, all three replicas passed, and the worst maximum position error was 0.0779 m. Both offline evidence verifiers passed. Native recording replay was reported complete by the operator. [Fresh baseline report](../data/baseline_20261205_174311_665407/baseline_report.json) · [Phase 7 verification](../results/cp2/phase7/Phase_07_Report.md)

## Phase 1–6 measurements

| Phase | Recorded result |
| --- | --- |
| 1 · Fixed-step telemetry | 300 ticks, 73.33 m reported travel, and 6.7096 m/s final speed. [Run summary](../results/phase1/run_summary.txt) |
| 2 · Native recording and hashes | 300 ticks, 56.49 m reported travel, 0.0066 m/s final speed, and a 1,195,502-byte native recording. [Run summary](../results/phase2/run_summary.txt) |
| 3 · Provenance manifest | 300 ticks on CARLA client and server 0.9.16, with a verified manifest self-hash. [Run summary](../results/phase3/run_summary.txt) |
| 4 · E1 reproducibility | 18 of 20 trials passed the combined tolerances. The divergent traces reached about 0.8794 m maximum position error. [E1 evidence](../results/phase4/verification.json) |
| 5 · Independent oracle | The archived nominal case returned PASS and the recorded failure case returned FAIL. [Nominal result](../results/phase5/oracle_Passnominal.json) · [Failure result](../results/phase5/oracle_FAIL.json) |
| 6 · Consolidated baseline | The original archived baseline passed 3 of 3 replicas with a reported 0.0 m worst maximum position error. The fresh December baseline above is a separate campaign. [Archived baseline summary](../results/phase6/baseline_summary.txt) |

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

The live acceptance procedure uses `verify_run.py` on the fresh reference folder and `verify_baseline.py` on the complete baseline folder, followed by a separate native recording replay. The Phase 7 report records the December execution of this procedure.

The original archived runs do not contain per-tick raw road distances. These
missing data cannot be reconstructed honestly and are not backfilled. New runs
write the complete input evidence. The CP1 audit report records this distinction.

## CP2 boundary

Coverage metrics, parameterized multi-actor exploration, a random-testing
comparison, coverage-guided generation and counterexample minimization are CP2.
They do not block the CP1 software freeze and are not presented as implemented.
