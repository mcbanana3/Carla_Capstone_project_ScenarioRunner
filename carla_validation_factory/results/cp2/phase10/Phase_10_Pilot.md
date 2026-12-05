# CP2 Phase 10 · Coverage and demonstration video pilot

**Status as of 6 December 2026 (IST).** The lead-braking coverage preview and both live crossing variants are documented below. The campaign has a versioned two-family engineering coverage adapter. Formal coverage acceptance still requires validated campaign callback completeness and a frozen feasible catalog.

Phase 10 measures which combinations of inputs and observed behaviors the test campaign exercises. This pilot uses the existing Town01 lead-braking runs. It records pairwise input bins for ego target speed, lead target speed, initial gap, trigger time, and brake command. It also records observed behavior cells based on the minimum gap, peak post-trigger closing speed, and whether the ego braked after the trigger.

The input catalog has 144 declared pairwise combinations before geometric feasibility filtering. Each lead-braking case contributes ten candidate pairs. Coverage changes carry the versioned definition hash and identify which cells are new. Inconclusive runs retain their preview observations and receive zero accepted coverage credit.

## How the metrics are calculated

For each run, the five input values map into five bins. For example, the ego speed edges are 6, 8, 10, 12 and 14 m/s. A speed of 8.0 m/s belongs to the 8–10 m/s interval, and the final interval includes its upper bound of 14.0 m/s. The tracker combines each feature with each of the other features once. Five features give ten distinct feature pairs per case. Repeating the same inputs revisits those pairs.

The declared denominator is 144 because four features have four bins and the normalized lead brake has three bins. Six pairs between the four-bin features contribute 96 cells, and four pairs with brake contribute another 48. This is a combinatorial pilot denominator. The main study denominator must reflect a frozen feasible catalog for both families.

The behavioral cell combines the minimum footprint gap, peak positive post-trigger closing speed projected along the initial ego heading, and whether the ego applied any positive brake after the trigger. Gap bins use thresholds of 1, 3 and 5 m. Closing-speed bins use 1, 3 and 6 m/s. Collision episodes are tracked separately from the behavioral cell.

## Offline pilot readings

| Reading | Result |
|---|---:|
| Live lead-braking attempts in the pilot corpus | 4 |
| Distinct pilot cases | 2 |
| Candidate input pairs across both cases | 19 of 144 declared |
| Candidate behavior cells | 2 |
| Accepted input pairs and behavioral cells | 0 and 0 |
| Offline tests passed | 82 |

Nominal and stress each contributed ten candidate pairs, with one pair in common. Their rendered repeats remain separate evidence attempts under their respective pilot case IDs. The cases share the single Town01 straight route. All four observations remain inconclusive because collision callback completeness has not been verified.

## Crossing route survey

The live survey searches Town01 junctions for two distinct directed lane paths that cross at an interior point, rejects shallow crossings and vertically separated paths, and includes sampled approaches and exits. The report records the junction, route coordinates, crossing angle, conflict point and map fingerprint. Survey candidates still need traffic-control review, a live spawn check, and a crossing fixture run before they can support a feasible coverage denominator.

The live survey found **36 candidate route pairs**. The first candidate's conflict point was at **(336.769, 1.995) m** with a **50.99°** crossing angle. These counts describe map geometry. The survey did not execute vehicle interactions.

The crossing runner loads survey index 1 at junction 26 and measures projected footprint occupancy in a 2.00 m-radius conflict zone. The nominal fixture holds the crossing car for 4.00 s. The tight fixture releases both vehicles at tick zero. Both use a 0.05 s timestep and an 18.00 s horizon. Both BasicAgent controllers ignore traffic lights under the controlled fixture policy.

The [first live attempt](run_20261205_191545_615946/crossing_report.json) stopped during waypoint reconstruction. The revised resolver checks the surveyed location first and applies bounded same-lane recovery at OpenDRIVE endpoints. The [second attempt](run_20261205_191737_861915/crossing_report.json) captured 15 snapshots before a bounding-box RPC timeout. The [third attempt](run_20261205_192015_496150/crossing_report.json) captured 11 snapshots before the same kind of RPC timed out in BasicAgent. Both subsequent variants completed after telemetry and BasicAgent switched to snapshot-backed vehicle data and cached geometry.

The original nominal run used point occupancy and returned no arrivals. Its closest projected footprints passed 0.031 m and 0.194 m from the point. The nominal review applied the later zone definition to the same saved trace.

| Crossing fixture | Ego arrival | Crossing arrival | Arrival offset | Minimum gap | Matched video frames |
|---|---:|---:|---:|---:|---:|
| [Nominal zone review](nominal_conflict_zone_review/review.json) | 6.10 s | 10.50 s | +4.40 s | 29.00 m | 361 |
| [Tight live run](run_20261205_192642_432844/crossing_report.json) | 6.10 s | 7.65 s | +1.55 s | 2.41 m | 361 |

| Conflict-zone occupancy | Nominal | Tight |
|---|---:|---:|
| Ego first–last occupied sample | 6.10–7.10 s | 6.10–7.10 s |
| Crossing vehicle first–last occupied sample | 10.50–11.50 s | 7.65–9.45 s |
| Occupied samples, ego / crossing vehicle | 21 / 21 | 21 / 37 |
| Simultaneously occupied samples | 0 | 0 |

The selected pair's zone center was at (336.813, 2.055) m, distinct from the index 0 survey example above. The nominal gap comes from the saved zone review and the tight gap from the live report.

Both completed runs are inconclusive for collision-evidence acceptance. The tight variant had zero simultaneous conflict-zone ticks. Phase 11 added five crossing runs with offsets of +1.55 to +4.40 s and minimum gaps of 2.41–29.00 m. [Nominal video](nominal_conflict_zone_review/chase_metrics.mp4) · [Tight video](run_20261205_192642_432844/chase_metrics.mp4) · [Phase 11 results](../../../docs/cp2/PHASE11.md)

## Annotated coverage demonstration

The [combined Phase 10 video](coverage_live_demo/phase10_coverage_demo.mp4) uses the new live nominal run and the previously recorded live stress run. The output has **322 frames**, and each clip matches **121 measurement frames** to its source run. The overlay identifies the ego and lead, describes ScenarioRunner's role, and displays the live measurements, braking trigger, and cumulative coverage preview.

| Clip | Live source run | New candidate pairs | Cumulative candidate pairs | Cumulative behavior cells | Accepted input pairs |
|---|---|---:|---:|---:|---:|
| Nominal | `run_20261205_190357_148300` | 10 | 10 | 1 | 0 |
| Stress | `run_20261205_184039_631698` | 9 | 19 | 2 | 0 |

The demonstration videos display boxed labels for world frame, simulation time, ego and lead speed, surface gap, closing speed, brake commands, trigger, and the run summary. Each overlay uses the exact frame IDs from the video and the measurement bundle. Setup frames display their measurement status. The original videos remain the source footage.

For a new lead-braking run, use `run_cp2_lead_brake.py --record-video` with the route and CARLA installation arguments. The results folder contains `chase.mp4` and `chase_metrics.mp4`. The run report gives the source and annotated checksums and the number of camera frames matched to measurement snapshots.

## Remaining work before the main campaign

1. Validate first- and last-tick callback capture and drain behavior in the campaign runners. The standalone Phase 11 controls passed 6 of 6 checks, with expected contact at ticks 71–83.
2. Survey feasible cells and freeze coverage definitions for both scenario families.
3. Extend the saved pilot corpus to both families and verify case identity, evidence links, novelty, and parentage under the frozen definitions.
4. Use the same coverage and video-label rules for the random and guided methods. Keep comparable live campaigns on the same recording policy and render annotated demonstration clips from selected saved runs.

## Evidence

- [Coverage preview with all four attempts](lead_brake_corpus/coverage_preview.json)
- [Hash-bound pilot corpus](lead_brake_corpus/pilot_corpus.json)
- [Live crossing survey](run_20261205_185953_739191/crossing_survey.json)
- [Combined video coverage report and checksum](coverage_live_demo/coverage_preview.json)
- [Nominal overlay](lead_brake_preview/nominal_run_20261205_184025_900551_metrics.mp4)
- [Stress overlay](lead_brake_preview/stress_run_20261205_184039_631698_metrics.mp4)
- [Offline test results](offline_tests.txt)
