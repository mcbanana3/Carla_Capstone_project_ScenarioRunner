# CP2 Phase 12 · Saved-case confirmation

The engineering confirmation workflow reruns saved lead-braking and crossing cases with their original execution seed, route or survey, scenario settings, and recording policy. It bypasses the generator. Each repetition has a separate directory with its worker log, saved evidence, and annotated video when the source case used recording.

**Engineering closeout, 6 December 2026 (IST).** Both saved cases completed all five live repeats on CARLA 0.9.16. Every comparison included 361 snapshots per trace, from tick 0 through tick 360, over an 18.00 s horizon. Six of ten repetitions passed strict trajectory comparison. Fixture event ticks matched exactly in all ten. Collision mechanism and collision timing remained unresolved in all ten because the campaign evidence was inconclusive.

## Measured results

| Saved case | Execution seed | Completed | Strict trace pass | Exact fixture timing | Collision mechanism and timing |
|---|---:|---:|---:|---:|---|
| Lead braking | 2945852622 | 5/5 | 3/5 | 5/5 | 5 unresolved |
| Nominal crossing | 3815660008 | 5/5 | 3/5 | 5/5 | 5 unresolved |

| Case and repeat | Strict trace | Ego max position error (m) | Ego max speed error (m/s) | Other vehicle max position error (m) | Other vehicle max speed error (m/s) |
|---|---|---:|---:|---:|---:|
| Lead braking 1 | Fail | 0.9761 | 3.0988 | 0.3557 | 1.6914 |
| Lead braking 2, 4, 5 (each) | Pass | 0.0096 | 0.1237 | 0.0000 | 0.0000 |
| Lead braking 3 | Fail | 0.4745 | 1.7982 | 0.2865 | 1.2471 |
| Crossing 1 | Pass | 0.0264 | 0.0656 | 0.0000 | 0.0000 |
| Crossing 2 | Pass | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| Crossing 3 | Pass | 0.0121 | 0.0732 | 0.0046 | 0.0187 |
| Crossing 4, 5 (each) | Fail | 0.5490 | 1.8292 | 0.0046 | 0.0187 |

The lead-brake trigger matched tick 85 (4.25 s) in all five repeats. Both vehicles exceeded the speed tolerance in repeats 1 and 3. The ego also exceeded the position tolerance in repeat 1. For crossing traffic, the release matched tick 80 (4.00 s), the ego occupied the conflict zone from ticks 122–142 (6.10–7.10 s), and the crossing vehicle occupied it from ticks 210–230 (10.50–11.50 s). The ego exceeded both the position and speed tolerances in repeats 4 and 5. Yaw stayed within tolerance for both vehicles in every repeat.

The source and repeat manifests contained 48 SHA-256 entries in total. All matched the saved reports, trace evidence, raw chase videos, and annotated videos. The offline suite passed 92 tests.

- [Lead-braking confirmation](../../results/cp2/phase12/run_20261206_104036_520620/confirmation.json) · [Annotated replay of repeat 1](../../results/cp2/phase12/run_20261206_104036_520620/repeat_01/chase_metrics.mp4)
- [Crossing confirmation](../../results/cp2/phase12/run_20261206_104319_351963/confirmation.json) · [Annotated replay of repeat 4](../../results/cp2/phase12/run_20261206_104319_351963/repeat_04/chase_metrics.mp4)

## Run the engineering controls

From the repository root in PowerShell, start with CARLA 0.9.16 on port 2000 and no other active simulation client. The following commands request five fresh repetitions per case.

```powershell
$python = ".\.venv-cp2\Scripts\python.exe"
$factory = "carla_validation_factory"
$confirm = "$factory/scripts/confirm_cp2_case.py"
$source = "$factory/results/cp2/phase11/engineering_seed42_snapshot"
$route = "$factory/results/cp2/phase8/run_20261205_182416_687816/route.json"
$survey = "$factory/results/cp2/phase10/run_20261205_185953_739191/crossing_survey.json"

& $python $confirm --carla-root C:\CARLA_0.9.16 --source-run "$source/call_0001/run" --route $route
& $python $confirm --carla-root C:\CARLA_0.9.16 --source-run "$source/call_0002/run" --survey $survey
```

Each invocation prints its `confirmation.json` path under `results/cp2/phase12/`. The report includes source and repetition hashes and lists each trace, event, and collision result. Both selected engineering references used annotated chase video.

## How to read the report

| Check | Interpretation |
|---|---|
| Strict trace | Requires a full valid horizon and matching measurement lengths. Compares ego and the required adversary separately using 0.50 m planar position, 5° yaw, 0.50 m/s speed, and 1.00 m final planar position tolerances. Gaps or missing roles invalidate the trace. A shorter run can show common-prefix diagnostics only. |
| Fixture event timing | Compares the scheduled brake trigger or crossing release and conflict-zone arrival and exit, with a two-tick tolerance. |
| Collision mechanism and timing | Rejudges saved callbacks and compares semantic actor pairs and episode timing. Inconclusive callback evidence gives an unresolved result even if trajectories agree. |

## Formal E4 acceptance

These two engineering controls establish execution, comparison, and evidence binding. The four strict mismatches remain part of the measured result. Formal E4 still depends on eligible discovery cases with complete campaign collision evidence and on freezing and applying the seeded selection across families and signatures. The protocol calls for five fresh repetitions of each selected critical case and counts a mechanism as confirmed when it recurs in at least four. [E4 protocol](EXPERIMENTS.md#7-e4-reproducibility-of-discoveries)
