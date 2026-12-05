# CP2 Phase 10 · Coverage and demonstration video pilot

Phase 10 measures which combinations of inputs and observed behaviors the test campaign exercises. This pilot uses the existing Town01 lead-braking runs. It records pairwise input bins for ego target speed, lead target speed, initial gap, trigger time, and brake command. It also records observed behavior cells based on the minimum gap, peak post-trigger closing speed, and whether the ego braked after the trigger.

The input catalog has 144 declared pairwise combinations before geometric feasibility filtering. Each lead-braking case contributes ten candidate pairs. Coverage changes carry the versioned definition hash and identify which cells are new. Inconclusive runs retain their preview observations and receive zero accepted coverage credit.

The demonstration videos display boxed labels for world frame, simulation time, ego and lead speed, surface gap, closing speed, brake commands, trigger, and the run summary. Each overlay uses the exact frame IDs from the video and the measurement bundle. Setup frames display their measurement status. The original videos remain the source footage.

## Remaining work before the main campaign

1. Validate collision sensor completeness and integrate the crossing-traffic fixture.
2. Survey feasible cells and freeze coverage definitions for both scenario families.
3. Add a persistent corpus with case identity, evidence links, novelty, and parentage.
4. Use the same coverage and video-label rules for the random and guided methods. Keep comparable live campaigns on the same recording policy and render annotated demonstration clips from selected saved runs.

## Evidence

- [Coverage preview](lead_brake_preview/coverage_preview.json)
- [Nominal overlay](lead_brake_preview/nominal_run_20261205_184025_900551_metrics.mp4)
- [Stress overlay](lead_brake_preview/stress_run_20261205_184039_631698_metrics.mp4)
- [Offline test results](offline_tests.txt)
