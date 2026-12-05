# CARLA validation factory CP1

CP1 implements controlled fixed-step CARLA execution, synchronized ego telemetry,
native recording, SHA-256 evidence integrity, provenance, tolerance-based
re-execution verification, an independent failure oracle, and a consolidated
nominal baseline. Coverage-guided generation and counterexample minimization
belong to CP2.

The current software and the original archived evidence pass the closure audit.
The modified capture pipeline still needs a fresh CARLA server acceptance run;
the offline test suite includes a fake-simulator orchestration test, not a physics
simulation. See [CP1 status](docs/CP1_STATUS.md) and the machine-readable
[closure report](results/cp1/closure_report.json).

## Environment

Use 64-bit Python 3.10, CARLA server 0.9.16 and the same client release.
The original `.venv` references another machine and is retained as an archive.
The working replacement is the workspace-level `.venv-cp1`.

From the workspace root, create or repair the environment:

```powershell
& .\carla_validation_factory\scripts\setup_cp1.ps1 -PythonExe 'C:\path\to\Python310\python.exe'
& .\.venv-cp1\Scripts\python.exe -m pip check
```

Package installation requires internet access or a configured local package index.
`-OfflineOnly` installs the dependencies for tests, analysis and plotting without
the CARLA client; it does not mean that pip can install without a package source.
The exact tested Python 3.10 environment is recorded in
`requirements-cp1-lock.txt`; install it with `python -m pip install -r` when
recreating that environment. The server executable is a separate installation.
The CARLA API, numpy, YAML, plotting and test dependencies are sufficient for the
custom CP1 pipeline. ScenarioRunner has its own `requirements.txt`.

## Offline verification

Run from the workspace root:

```powershell
& .\.venv-cp1\Scripts\python.exe carla_validation_factory\scripts\close_cp1.py
```

This runs the tests, parses current Python sources, verifies archived hashes and
manifests, and recomputes both archived baseline comparisons and all 20 E1
comparisons. It writes `results/cp1/closure_report.json`, `tests.xml` and
`pytest_output.txt` inside the framework. Archived data is never rewritten.
It exits nonzero on a failed check.

## Live baseline

Start the separately installed CARLA 0.9.16 server on `127.0.0.1:2000`.
Then run these commands from `carla_validation_factory`:

```powershell
& ..\.venv-cp1\Scripts\python.exe scripts\run_baseline.py config\baseline_config.yaml
& ..\.venv-cp1\Scripts\python.exe scripts\verify_run.py data\baseline_<new-id>\run_ref
& ..\.venv-cp1\Scripts\python.exe scripts\verify_baseline.py data\baseline_<new-id>
```

Replace `<new-id>` with the generated directory name. A successful nominal
baseline exits zero only when all module checks pass, all replicas pass and the
oracle returns PASS. Connection reloads the configured map. Run on a dedicated
simulator instance. Client and server versions must match.

New reference folders contain:

| File | Purpose |
| --- | --- |
| `telemetry.csv` | Vehicle state and controls sampled after each simulation tick |
| `meta.json` | Configuration, versions and row count |
| `recording.log` | Native recorder evidence, when enabled |
| `oracle_inputs.json` | Collision callbacks, per-tick lane distances and other-actor traces |
| `oracle.json` | Verdict computed from the saved inputs |
| `hashes.json` | Artifact digests and sizes |
| `manifest.json` | Configuration, host, versions, source fingerprints and evidence digests |

Each replica stores telemetry, metadata, oracle inputs, verification and artifact
hashes. Its full verification and evidence inventory are bound into the self-hashed
baseline report. `verify_run.py` checks new reference runs and rejudges the oracle
offline. `verify_baseline.py` also checks the baseline self-hash and recomputes all
bound replica comparisons and artifact inventories. Original CP1 folders predate
`oracle_inputs.json` and remain legacy data.

## Other commands

Run from `carla_validation_factory` with the working environment:

```powershell
& ..\.venv-cp1\Scripts\python.exe scripts\run_phase5.py config\nominal_config.yaml
& ..\.venv-cp1\Scripts\python.exe scripts\reproduce_run.py config\sim_config.yaml
& ..\.venv-cp1\Scripts\python.exe scripts\replay_run.py data\<run-id>\recording.log
& ..\.venv-cp1\Scripts\python.exe scripts\plot_e1.py 20260927_200518
```

The reproduce command exits nonzero if any trial fails; 18/20 is the expected
archived E1 result, not a promise about a fresh run. Native recorder replay is a
visual demonstration. Reproducibility verification compares independent
re-executions, not telemetry recovered from native replay.

## Verdicts and limitations

The verifier rejects empty, unequal-length, malformed, nonfinite or time-misaligned
traces. Timestamped traces must agree in simulation time; synthetic untimed inputs
use explicit row-index alignment. Warm-up must leave at least one comparison tick.
Verdicts use unrounded errors; displayed metrics are rounded.

The oracle uses PASS and FAIL for valid evidence, INVALID for malformed or empty
evidence, and INCONCLUSIVE when required collision or road-distance evidence is
missing and no known failure is observed. Near-miss is critical but does not by
itself yield FAIL. The category precedence is collision, off-road, stuck,
near-miss, nominal. Unevaluated detectors are explicitly marked.

Off-road is a distance-to-driving-lane-centre proxy, not a road-polygon or vehicle
footprint check. Near-miss requires other actors and is inactive in the original
single-actor experiments. The 120-tick nominal run is shorter than the configured
140-tick stuck observation horizon. Collision callbacks count contacts, not
distinct crash episodes. Hashes provide integrity relative to stored digests;
they do not authenticate authorship or prevent an attacker from recomputing an
entire evidence bundle.

The custom executor currently calls CARLA directly; ScenarioRunner is a separate
checkout and its commit is recorded. Formal PROV-DM serialization and integration
with ScenarioRunner's scenario manager are not claimed.

Paper corrections and replacement wording are in
[CP1 paper corrections](docs/CP1_PAPER_CORRECTIONS.md).

## CP2 planning

The [CP2 plan](docs/cp2/README.md) defines proposed phases 7-15, core and optional
scope, and readiness requirements. Supporting documents cover
[architecture and data contracts](docs/cp2/ARCHITECTURE.md),
[E2-E6 experiments](docs/cp2/EXPERIMENTS.md), and the
[implementation backlog](docs/cp2/BACKLOG.md). No CP2 runtime implementation or
new experiment results are implied by these documents.

## Review bundle

`output/release/CP1_review_bundle.zip` contains the custom framework's source,
tests, documentation, correction addendum, audit results and original experiment
artifacts. The adjacent SHA-256 file identifies that exact bundle. Environments,
caches and the separate upstream ScenarioRunner checkout are excluded.

To rebuild after an audit, generate the addendum with
`python scripts/build_cp1_addendum.py` (requires the optional document tool
`reportlab`), then run `python scripts/package_cp1.py`. The package command verifies
every archived file against its workspace contents. Do not treat this review
bundle as evidence of a fresh live simulator acceptance run.
