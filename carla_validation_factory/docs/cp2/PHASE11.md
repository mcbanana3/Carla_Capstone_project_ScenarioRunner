# Phase 11 manual validation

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

## E2 acceptance

The current runners label collision callback completeness as unverified. This yields inconclusive observations and zero accepted coverage. Validate callback completeness, approve the feasible catalog for both scenario families, and freeze the coverage and critical-signature definitions before using live results to evaluate guided search.

After those gates pass, the E2 plan calls for five paired seeds, both methods, and 30 proposals per campaign. Run the two methods serially on the same server, alternate which method runs first for each seed, and use separate output directories. Keep the first ten shared cases within each method's budget. Record the campaign summaries and inspection results before freezing E3.
