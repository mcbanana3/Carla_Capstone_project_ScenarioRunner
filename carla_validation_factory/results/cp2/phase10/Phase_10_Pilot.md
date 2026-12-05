# CP2 Phase 10 · Coverage and demonstration video pilot

Phase 10 measures which combinations of inputs and observed behaviors the test campaign exercises. This pilot uses the existing Town01 lead-braking runs. It records pairwise input bins for ego target speed, lead target speed, initial gap, trigger time, and brake command. It also records observed behavior cells based on the minimum gap, peak post-trigger closing speed, and whether the ego braked after the trigger.

The input catalog has 144 declared pairwise combinations before geometric feasibility filtering. Each lead-braking case contributes ten candidate pairs. Coverage changes carry the versioned definition hash and identify which cells are new. Inconclusive runs retain their preview observations and receive zero accepted coverage credit.

## How the metrics are calculated

For each run, the five input values map into five bins. For example, the ego speed edges are 6, 8, 10, 12 and 14 m/s. A speed of 8.0 m/s belongs to the 8–10 m/s interval, and the final interval includes its upper bound of 14.0 m/s. The tracker combines each feature with each of the other features once. Five features give ten distinct feature pairs per case. Repeating the same inputs revisits those pairs.

The declared denominator is 144 because four features have four bins and the normalized lead brake has three bins. Six pairs between the four-bin features contribute 96 cells, and four pairs with brake contribute another 48. This is a combinatorial pilot denominator. The main study denominator must reflect a frozen feasible catalog for both families.

The behavioral cell combines the minimum footprint gap, peak positive post-trigger closing speed projected along the initial ego heading, and whether the ego applied any positive brake after the trigger. Gap bins use thresholds of 1, 3 and 5 m. Closing-speed bins use 1, 3 and 6 m/s. Collision episodes are tracked separately from the behavioral cell.

## Offline pilot readings

| Reading | Result |
|---|---:|
| Live lead-braking attempts reviewed | 4 |
| Distinct pilot cases | 2 |
| Candidate input pairs across both cases | 19 of 144 declared |
| Candidate behavior cells | 2 |
| Accepted input pairs and behavioral cells | 0 and 0 |
| Offline tests passed | 78 |

Nominal and stress each contributed ten candidate pairs, with one pair in common. Their rendered repeats remain separate evidence attempts under their respective pilot case IDs. The cases share the single Town01 straight route. All four observations remain inconclusive because collision callback completeness has not been verified.

## Crossing route survey

The live survey searches Town01 junctions for two distinct directed lane paths that cross at an interior point, rejects shallow crossings and vertically separated paths, and includes sampled approaches and exits. The report records the junction, route coordinates, crossing angle, conflict point and map fingerprint. Survey candidates still need traffic-control review, a live spawn check, and a crossing fixture run before they can support a feasible coverage denominator.

The demonstration videos display boxed labels for world frame, simulation time, ego and lead speed, surface gap, closing speed, brake commands, trigger, and the run summary. Each overlay uses the exact frame IDs from the video and the measurement bundle. Setup frames display their measurement status. The original videos remain the source footage.

## Remaining work before the main campaign

1. Validate collision sensor completeness and integrate the crossing-traffic fixture.
2. Survey feasible cells and freeze coverage definitions for both scenario families.
3. Add a persistent corpus with case identity, evidence links, novelty, and parentage.
4. Use the same coverage and video-label rules for the random and guided methods. Keep comparable live campaigns on the same recording policy and render annotated demonstration clips from selected saved runs.

## Evidence

- [Coverage preview with all four attempts](lead_brake_corpus/coverage_preview.json)
- [Hash-bound pilot corpus](lead_brake_corpus/pilot_corpus.json)
- [Nominal overlay](lead_brake_preview/nominal_run_20261205_184025_900551_metrics.mp4)
- [Stress overlay](lead_brake_preview/stress_run_20261205_184039_631698_metrics.mp4)
- [Offline test results](offline_tests.txt)
