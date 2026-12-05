# CP2 Phase 7 · Environment and execution foundation

**Live foundation check passed on 5 December 2026.** The check used CARLA 0.9.16 on Windows and an actor-free Town01 scene.

## Objective and implementation

Phase 7 established the environment and timing contract for repeatable CP2 fixtures. A separate Python 3.10 environment was created and its dependencies locked. CARLA, BasicAgent, and ScenarioRunner imported successfully, and the package compatibility check passed. The scenario contract validates lead-braking inputs, gives each semantic scenario a stable ID, and uses the execution seed and environment and controller hashes to distinguish exact cases. The run lifecycle distinguishes complete horizons, verified early stops, and interrupted or incomplete evidence.

The reset adapter applies synchronous fixed-step settings before loading Town01 with settings preserved. It verifies the loaded map and physics settings, derives repeatable seed streams, and restores the original world settings after execution. ScenarioRunner advances the world during measurement. The dedicated smoke did not start Traffic Manager because it had no autopilot actors.

## Live readings

| Measurement | Run 1 | Run 2 |
|---|---:|---:|
| CARLA client / server | 0.9.16 / 0.9.16 | 0.9.16 / 0.9.16 |
| Map | Town01 | Town01 |
| Execution seed | 42 | 42 |
| Fixed timestep | 0.05 s | 0.05 s |
| Maximum physics substep / count | 0.01 s / 10 | 0.01 s / 10 |
| Observed world frames | 130097–130100 | 130110–130113 |
| Observed world simulation timestamps | 0.05, 0.10, 0.15, 0.20 s | 0.05, 0.10, 0.15, 0.20 s |
| Original world settings restored | Yes | Yes |

The OpenDRIVE SHA-256 matched across resets. Its value was `97a7f6ac67812567e5c8ee0599cd823b23f80f30f3f97c502212e38b72e2b709`. The live report’s hashes for the smoke runner and adapter matched the verified source. **64 offline tests passed**, including the 55 original CP1 tests.

The fresh CP1 prerequisite also passed. Its reference oracle reported nominal with zero observed collision callbacks, all three replicas passed within tolerance, and the worst reported maximum position error was **0.0779 m**. Both evidence verifiers returned success. Native replay was reported complete by the operator.

## Exceptions and scope

The first smoke timed out inside a world tick and was retained. The successful retry ran without Traffic Manager and used a watchdog deadline beyond the client RPC timeout. The underlying cause of the first stall was not isolated. The actor-free smoke verifies the reset and clock path. It provides no traffic or collision-sensor measurements and generated no chase video.

## Evidence

- [Passing live smoke](run_20261205_180323_290766/live_smoke.json)
- [Initial failed smoke](run_20261205_180005_759832/live_smoke.json)
- [Environment checks](environment_check.txt) and [offline tests](offline_tests.txt)
- [Fresh CP1 baseline](../../../data/baseline_20261205_174311_665407/baseline_report.json)
