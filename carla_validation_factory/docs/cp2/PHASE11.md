# CP2 Phase 11 · Search and campaign management

**Status as of 6 December 2026 (IST).** The live engineering smoke test and all six labeled collision controls passed. Formal Phase 11 acceptance remains open pending campaign-level callback validation, the two-family coverage and signature freeze, and the paired E2 pilot.

## Implementation

- The proposal generator alternates lead braking and crossing traffic. Random search samples continuously over speed, gap, and brake ranges and uniformly over discrete trigger ticks and crossing choices. The first ten slots use common initialization cases. Paired methods share the execution seed at each slot and use separate generation streams after initialization.
- Guided search weights eligible parents by inverse coverage-cell frequency, retains cases with new accepted input or behavior cells, and keeps a 20% uniform exploration probability. Mutations record their parent and the one or two changed fields. Out-of-domain mutations consume a slot as invalid proposals.
- The append-only SQLite ledger saves proposals, rejections, calls, retry links, evidence hashes, resource counts, and coverage deltas. An interrupted call remains visible on resume. Live calls run serially in separate workers with a per-call deadline. A retry uses the same proposal and execution seed.
- The lead-braking runner now uses same-tick vehicle snapshots and cached bounding boxes for BasicAgent. This addresses the earlier failure in which both lead-braking attempts timed out while reading a vehicle bounding box. The earlier campaign retains its own ledger and logs.

## Live smoke-test results

The Town01 engineering campaign used CARLA 0.9.16, random search, master seed 42, crossing survey candidate index 1, a 0.05 s fixed timestep, and an 18.00 s measurement horizon per call. The campaign allowed one retry, a 120 s call deadline, and a 1,800 s campaign call-time budget. All ten slots belonged to the common initialization stage, so the live results exercise campaign execution and accounting. Guided mutation and resume behavior were verified offline.

| Metric | Result |
|---|---:|
| Slots proposed / finished | 10 / 10 |
| Simulator calls | 10 |
| Lead-braking / crossing calls | 5 / 5 |
| Nominal / tight crossing calls | 2 / 3 |
| Completed horizons | 10 |
| Invalid proposals / duplicates / retries | 0 / 0 / 0 |
| Measurement ticks | 3,600 |
| Recorded call wall time | 185.92 s |
| Recorded call artifact size | 30,634,057 bytes |
| Inconclusive evidence / complete evidence | 10 / 0 |
| Accepted input cells / behavior cells | 0 / 0 |
| Accepted distinct collision signatures | 0 |
| Offline tests passed | 88 |

| Call | Family or variant | Execution seed | Minimum gap (m) | Crossing arrival offset (s) |
|---|---|---:|---:|---:|
| 0001 | Lead braking | 2945852622 | 2.56 | — |
| 0002 | Nominal crossing | 3815660008 | 28.99 | +4.40 |
| 0003 | Lead braking | 876526006 | 2.56 | — |
| 0004 | Tight crossing | 2881781892 | 2.41 | +1.55 |
| 0005 | Lead braking | 3401107798 | 2.62 | — |
| 0006 | Tight crossing | 1807675348 | 2.41 | +1.55 |
| 0007 | Lead braking | 3323971877 | 2.57 | — |
| 0008 | Nominal crossing | 1406006264 | 29.00 | +4.40 |
| 0009 | Lead braking | 578899405 | 2.57 | — |
| 0010 | Tight crossing | 1579963764 | 3.09 | +1.75 |

Positive crossing offsets mean the crossing vehicle entered the conflict zone after the ego vehicle. The two nominal runs measured +4.40 s, and the three tight runs measured +1.55 to +1.75 s. Minimum gaps ranged from 2.56 to 2.62 m for lead braking and 2.41 to 29.00 m for crossing traffic. The reports recorded zero collision episodes across the ten calls. Campaign callback completeness remains unverified, so that count describes the recorded observations.

### Evidence and annotated video

All ten saved evidence SHA-256 hashes matched their run reports. Both annotated video hashes matched the campaign summary, and each overlay matched 361 camera frames to measurement snapshots, including tick zero.

- [Campaign summary](../../results/cp2/phase11/engineering_seed42_snapshot/summary.json) and [attempt ledger](../../results/cp2/phase11/engineering_seed42_snapshot/campaign.sqlite)
- [Lead-braking annotated video](../../results/cp2/phase11/engineering_seed42_snapshot/call_0001/run/chase_metrics.mp4) and [run report](../../results/cp2/phase11/engineering_seed42_snapshot/call_0001/run/lead_brake_report.json)
- [Crossing annotated video](../../results/cp2/phase11/engineering_seed42_snapshot/call_0002/run/chase_metrics.mp4) and [run report](../../results/cp2/phase11/engineering_seed42_snapshot/call_0002/run/crossing_report.json)
- [Earlier lead-braking timeout log](../../results/cp2/phase11/engineering_seed42/call_0001/worker.log)

## Reproduce the smoke test

Run the engineering smoke campaign from the repository root in PowerShell with CARLA 0.9.16 already running on port 2000. Use a dedicated server while the campaign resets and advances Town01.

```powershell
$python = ".\.venv-cp2\Scripts\python.exe"
$factory = "carla_validation_factory"
$campaign = "$factory/scripts/run_cp2_campaign.py"
$common = @(
    "--carla-root", "C:\CARLA_0.9.16",
    "--route", "$factory/results/cp2/phase8/run_20261205_182416_687816/route.json",
    "--survey", "$factory/results/cp2/phase10/run_20261205_185953_739191/crossing_survey.json",
    "--crossing-candidate", "1"
)
$output = "$factory/results/cp2/phase11/engineering_seed42_snapshot"
& $python $campaign @common --output $output --master-seed 42 --method random --slots 10
Get-Content "$output/summary.json"
```

The summary reports proposal slots, simulator calls, retries, evidence status counts, accepted coverage cells, and the file paths and SHA-256 hashes of the annotated videos. Both methods use the same recording policy. The first lead-braking and crossing proposals request footage. Original and annotated videos are saved in their respective call directories, alongside the run report and evidence.

After an interruption, confirm that the previous worker has exited. Reuse the same command and output directory with `--recover-interrupted` to account for the interrupted call and continue under the original budget.

If you previously ran `engineering_seed42`, finish or stop that campaign before running `engineering_seed42_snapshot`. The snapshot-backed lead-braking controller changes the campaign protocol hash, so the earlier ledger belongs to the earlier runner.

Verify that the engineering run accounts for all 10 slots and links any retries to the original call. Open both annotated videos listed in `summary.json` and check the matching report and measurement frames. Inspect `worker.log` in any failed call directory.

## Labeled collision controls

The Town01 callback validation ran three separated-vehicle controls and three expected-contact trials at a 0.05 s timestep. The separation controls held both vehicles stationary. In the contact trials, the ego drove into the braked target. The offline check required both vehicle sensors to report a positive-impulse event against each other on the same world frame, with a trace-derived vehicle gap at or below 0.35 m on that frame.

| Control | Passed | Snapshots per run | Minimum gap | Bilateral callback result |
|---|---:|---:|---:|---|
| Separated vehicles | 3 / 3 | 121 | 15.10 m | Zero callbacks in every run |
| Expected contact | 3 / 3 | 121 | 0.00 m | Both sensors agreed on 13 frames per run, at relative ticks 71–83 |

Independent offline rejudgment matched all six saved outcomes. All six evidence checksums and both video checksums matched the summary. Each video decoded and contained all 121 indexed frames.

- [Collision-control summary](../../results/cp2/phase11/callback_validation/run_20261205_200637_359196/summary.json)
- [Expected-contact chase video](../../results/cp2/phase11/callback_validation/run_20261205_200637_359196/contact_01/chase.mp4)
- [Separated-vehicle chase video](../../results/cp2/phase11/callback_validation/run_20261205_200637_359196/separation_01/chase.mp4)

## E2 acceptance

### Follow-up measurement-boundary controls

Three planned first-snapshot contacts and three planned final-snapshot contacts passed on live CARLA 0.9.16. Both sensors recorded positive impulses on the expected boundary frame in all six runs. The first-boundary controls measured ticks 71–78 and the final-boundary controls measured ticks 63–71, using contact tick 71 from the earlier controls. The fixture and both campaign runners now use the same eight-tick collection window after measurement ends. The saved control evidence preserves raw callbacks and drain frame IDs separately from measured callbacks. All six evidence hashes matched. [Boundary-control summary](../../results/cp2/phase11/callback_validation/run_20261206_110201_905474/summary.json)

Follow-up live lead-braking and crossing repeats each retained 361 measured snapshots, logged eight consecutive drain ticks, and passed the strict trace and fixture-timing checks. The first crossing attempt exited during video generation and was retained. A fresh retry completed and its saved artifact hashes matched. [Lead-braking check](../../results/cp2/phase12/run_20261206_110252_594451/confirmation.json) · [Crossing attempt](../../results/cp2/phase12/run_20261206_110310_231962/confirmation.json) · [Crossing retry](../../results/cp2/phase12/run_20261206_110350_627580/confirmation.json)

The controls establish boundary capture under the tested contact setup. Campaign-wide collision evidence stays inconclusive pending a validated completeness policy and qualifying discovery runs.

Offline rejudgment reproduced the saved interaction observations for all ten smoke-test calls and the conflict-zone results for all five crossing calls. Every call contained consecutive measurement ticks 0–360, and every evidence bundle matched its recorded SHA-256. All ten bundles contained zero raw collision callbacks. These traces verify the recording and rejudgment path and supply no positive-contact evidence for validating the callback stream.

The standalone controls verify contact capture during the measurement window and correct separation behavior. Contacts occurred at ticks 71–83, so first- and last-measurement-tick capture and drain behavior in the production runners still need validation. The campaign smoke runs retain their original inconclusive evidence status and zero accepted coverage. Approve the feasible catalog for both scenario families and freeze the coverage and critical-signature definitions before using live results to evaluate guided search.

After those gates pass, the E2 plan calls for five paired seeds, both methods, and 30 proposals per campaign. Run the two methods serially on the same server, alternate which method runs first for each seed, and use separate output directories. Keep the first ten shared cases within each method's budget. Record the campaign summaries and inspection results before freezing E3.
