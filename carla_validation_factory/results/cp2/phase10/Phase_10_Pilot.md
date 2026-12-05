# CP2 Phase 10 · Coverage and demonstration video pilot

**Status as of 6 December 2026 (IST).** The lead-braking coverage pilot, case catalog, live crossing geometry survey, and annotated live-run demonstration are complete. Full Phase 10 acceptance is pending live evidence validation and both-family coverage.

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

The crossing runner now loads a surveyed route pair, records two role-aligned vehicle traces, and measures footprint arrival and overlap at the conflict point. The nominal fixture holds the crossing car for the first 4.00 s. The tight fixture releases both vehicles at tick zero. Both use a 0.05 s timestep and an 18.00 s planned horizon. For this controlled engineering fixture, the two BasicAgent controllers ignore traffic lights. The live reports must establish actual arrival timing before the variants are used in the coverage catalog. Each run requests a chase video and exports an annotated copy with its measured results. Live execution of this runner is pending.

The [first live crossing attempt](run_20261205_191545_615946/crossing_report.json) stopped during waypoint reconstruction. The resolver now checks the exact surveyed position first, then attempts bounded same-lane recovery at OpenDRIVE endpoints. The report records any adjustment. A retry is needed to verify the change against the live map.

The [second live attempt](run_20261205_191737_861915/crossing_report.json) resolved both routes and captured 15 measurement snapshots before an RPC timed out during a bounding-box read. The run retained 12 raw camera frames. The telemetry registry now caches each actor's fixed local bounding box after the first successful read, and the chase camera uses the same snapshot pose as telemetry. A full live retry is pending.

The [next live attempt](run_20261205_192015_496150/crossing_report.json) captured 11 measurement snapshots and 8 camera frames before BasicAgent's own bounding-box RPC timed out. BasicAgent now reads both fixture vehicles through the same snapshot and cached geometry as telemetry. Its obstacle detection remains enabled for both vehicles. The updated controller data path has passed offline checks and still needs live verification.

The [following nominal run](run_20261205_192240_115459/crossing_report.json) completed its 18 s horizon and matched all 361 snapshots to video. The original point-occupancy metric returned no arrival for either vehicle. The closest projected footprints passed 0.031 m and 0.194 m from the point. A separate [pilot conflict-zone review](nominal_conflict_zone_review/review.json) applies a 2.00 m radius derived from half the narrower surveyed lane width. It reports ego arrival at 6.10 s, crossing arrival at 10.50 s, and a +4.40 s offset. The measured minimum inter-vehicle gap was 29.00 m. The [review video](nominal_conflict_zone_review/chase_metrics.mp4) uses the same live footage with the zone readings. The original report and video remain available. The tight fixture and callback completeness checks are still pending.

## Annotated coverage demonstration

The [combined Phase 10 video](coverage_live_demo/phase10_coverage_demo.mp4) uses the new live nominal run and the previously recorded live stress run. The output has **322 frames**, and each clip matches **121 measurement frames** to its source run. The overlay identifies the ego and lead, describes ScenarioRunner's role, and displays the live measurements, braking trigger, and cumulative coverage preview.

| Clip | Live source run | New candidate pairs | Cumulative candidate pairs | Cumulative behavior cells | Accepted input pairs |
|---|---|---:|---:|---:|---:|
| Nominal | `run_20261205_190357_148300` | 10 | 10 | 1 | 0 |
| Stress | `run_20261205_184039_631698` | 9 | 19 | 2 | 0 |

The demonstration videos display boxed labels for world frame, simulation time, ego and lead speed, surface gap, closing speed, brake commands, trigger, and the run summary. Each overlay uses the exact frame IDs from the video and the measurement bundle. Setup frames display their measurement status. The original videos remain the source footage.

For a new lead-braking run, use `run_cp2_lead_brake.py --record-video` with the route and CARLA installation arguments. After the live run, the same results folder contains `chase.mp4` and `chase_metrics.mp4`. The run report includes the source and annotated checksums and the number of camera frames matched to measurement snapshots. The map-only crossing survey does not capture video. The crossing fixture will need its own run and annotations once it drives both routes.

## Remaining work before the main campaign

1. Validate collision sensor completeness and integrate the crossing-traffic fixture.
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
