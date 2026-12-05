# CP2 Phase 9 · Multi-actor evidence and lead braking

**Four live lead-braking engineering runs completed on 5 December 2026.** The vehicle-gap observations were measured in CARLA. A final safety verdict is pending validation of collision-sensor completeness.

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

Both videos are 960 × 540 at 20 fps, about 8.05 s each. Their capture includes setup footage as well as the measurement interval. The evidence and video checksums matched for both rendered runs. The saved unrendered observations were independently reproduced offline. **75 offline tests passed.**

## Exceptions and acceptance

The first live attempt exposed a behavior-tree method shadowed by an integer counter. The second stopped because a newly spawned actor had not appeared in the initial world snapshot. The counter was renamed and the manager was allowed up to ten ticks to wait for both actors before settling. The two successful unrendered runs each needed one readiness frame. The failed attempts remain in the evidence history.

The stress cases produced smaller measured gaps in these runs. The rendered repeats also produced different minima from the unrendered originals, so these engineering runs do not establish repeatability or a causal effect of recording. Both variants changed the initial gap, ego target and lead braking strength together. No callback was observed, and all four assessments remained **INCONCLUSIVE** because callback completeness was unverified. The remaining Phase 9 acceptance work includes first- and last-tick collision checks, encounter-level near-miss classification, context-aware progress checks, and live evidence from the crossing fixture.

## Evidence

- [Offline test results](offline_tests.txt)
- [Behavior-tree failure](run_20261205_183256_725454/lead_brake_report.json) and [actor-readiness failure](run_20261205_183503_400861/interaction_evidence.json)
- [Rendered nominal evidence](run_20261205_184025_900551/interaction_evidence.json) and [rendered stress evidence](run_20261205_184039_631698/interaction_evidence.json)
