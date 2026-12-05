# CP2 Phase 9 · Multi-actor evidence and lead braking

**Five live lead-braking engineering runs completed on 5 December 2026.** Four form the original comparison below. A fifth rendered nominal run was added for the Phase 10 coverage demonstration.

## Objective and implementation

The fixture placed an ego and a lead vehicle on the surveyed Town01 lane. BasicAgent drove the ego. ScenarioRunner applied the scheduled lead brake and advanced the world. The actor registry captured both roles from common simulation snapshots and stored poses, velocities, bounding-box vertices and applied controls. Offline assessment measured footprint separation, grouped contact callbacks by actor pair and frame gap, and distinguished invalid or incomplete evidence from a complete capture.

Each run had a **40-tick (2.00 s) settling interval**, a **120-tick (6.00 s) measurement horizon**, and **121 measurement snapshots** including tick zero. The lead brake was issued at measurement tick **40 (2.00 s)** and appeared in the control recorded for tick 41. Both variants used a lead target speed of **7.00 m/s**, execution seed **42**, and a fixed timestep of **0.05 s**.

| Fixture setting | Nominal | Stress |
|---|---:|---:|
| Measured initial footprint gap | 20.0000 m | 8.0000 m |
| Ego target speed | 9.00 m/s | 12.00 m/s |
| Lead brake command, normalized 0–1 | 0.50 | 1.00 |

## Live readings

| Run | Min. footprint gap | Ego / lead speed at trigger | Ego / lead speed at horizon | Observed callbacks | Chase video |
|---|---:|---:|---:|---:|---|
| [Nominal](run_20261205_183633_100522/lead_brake_report.json) | 3.292 m | 8.603 / 6.689 m/s | 0.721 / 0.000 m/s | 0 | — |
| [Stress](run_20261205_183644_597368/lead_brake_report.json) | 2.583 m | 5.119 / 7.529 m/s | 0.000 / 0.000 m/s | 0 | — |
| [Nominal, rendered](run_20261205_184025_900551/lead_brake_report.json) | 3.196 m | 8.714 / 7.572 m/s | 0.651 / 0.000 m/s | 0 | [161 frames](run_20261205_184025_900551/chase.mp4) |
| [Stress, rendered](run_20261205_184039_631698/lead_brake_report.json) | 2.951 m | 5.622 / 6.689 m/s | 0.344 / 0.000 m/s | 0 | [161 frames](run_20261205_184039_631698/chase.mp4) |
| [Nominal, coverage demo repeat](run_20261205_190357_148300/lead_brake_report.json) | 3.314 m | 8.603 / 6.689 m/s | 0.479 / 0.000 m/s | 0 | [Annotated video](run_20261205_190357_148300/chase_metrics.mp4) |

All five runs reached their smallest recorded gap at the last sample, tick 120 (6.00 s). The table reports minimum gaps within the measured window.

Both videos are 960 × 540 at 20 fps, about 8.05 s each. Their capture includes setup footage as well as the measurement interval. The evidence and video checksums matched for both rendered runs. The saved unrendered observations were independently reproduced offline. **75 offline tests passed.**

## Exceptions and acceptance

The first live attempt exposed a behavior-tree method shadowed by an integer counter. The second stopped because a newly spawned actor had not appeared in the initial world snapshot. The counter was renamed and the manager was allowed up to ten ticks to wait for both actors before settling. The two successful unrendered runs each needed one readiness frame. The failed attempts remain in the evidence history.

The stress cases produced smaller measured gaps in the four original runs. Their rendered and unrendered minima differed. The variants changed initial gap, ego target speed, and brake strength together, so the results do not establish a causal effect for any single input. The fifth run measured a 3.314 m minimum gap and matched 121 measurement snapshots to its annotated video. All five runs recorded zero collision episodes and retained **INCONCLUSIVE** evidence status. [Additional nominal run](run_20261205_190357_148300/lead_brake_report.json)

Phase 11 extended the snapshot-backed controller to lead braking and completed five generated lead-braking runs with minimum gaps of 2.56–2.62 m. Crossing traces were also captured and rejudged offline. Three known-contact controls captured matching callbacks on both sensors at ticks 71–83, and three separation controls recorded no callbacks. First- and last-measurement-tick callback checks in the campaign runners, encounter-level near-miss classification, and context-aware progress checks remain open. [Phase 11 results](../../../docs/cp2/PHASE11.md)

## Generated lead-braking measurements

The later Phase 11 runs each captured 361 snapshots over 18.00 s. The table uses measured initial footprint gaps and the saved trigger tick.

| Campaign call | Initial gap | Brake trigger | Minimum gap |
|---|---:|---:|---:|
| 0001 | 26.868 m | 4.25 s | 2.559 m |
| 0003 | 19.300 m | 4.20 s | 2.563 m |
| 0005 | 35.208 m | 4.95 s | 2.619 m |
| 0007 | 26.492 m | 2.10 s | 2.567 m |
| 0009 | 22.409 m | 3.70 s | 2.565 m |

[Campaign results and evidence](../../../docs/cp2/PHASE11.md#live-smoke-test-results)

## Evidence

- [Offline test results](offline_tests.txt)
- [Behavior-tree failure](run_20261205_183256_725454/lead_brake_report.json) and [actor-readiness failure](run_20261205_183503_400861/interaction_evidence.json)
- [Rendered nominal evidence](run_20261205_184025_900551/interaction_evidence.json) and [rendered stress evidence](run_20261205_184039_631698/interaction_evidence.json)
