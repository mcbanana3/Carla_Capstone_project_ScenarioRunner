# CARLA Scenario Coverage and Safety Validation Factory

Controlled simulation, reproducibility measurement, evidence provenance and independent failure evaluation for CARLA.

This project builds the experimental foundation for testing autonomous-driving scenarios: execute a configuration, capture what happened, preserve its evidence, compare repeated executions, and judge failures independently of the scenario's own success criteria.

**Current milestone: CP1 software and archived evidence verified.** The recorded simulator experiments are from September 2026. The December 2026 closure revision adds stronger validation and evidence handling; its **55 offline tests pass**. A fresh CARLA baseline and native recording replay are still required for live acceptance of that revision. Coverage-guided generation and counterexample minimization belong to CP2.

![CARLA ego vehicle in the recorded demonstration](results/demo/frames/frame_00216780.png)

*A saved chase-camera frame from the project demonstration. Demo screenshots illustrate the simulation; numerical findings below are linked to their telemetry and reports.*

## Contents

- [Project scope](#project-scope)
- [Architecture](#architecture)
- [Repository structure](#repository-structure)
- [Implementation phases](#implementation-phases)
- [Experimental results and figures](#experimental-results-and-figures)
- [Demo image gallery](#demo-image-gallery)
- [Installation](#installation)
- [Running the project](#running-the-project)
- [Evidence and verification](#evidence-and-verification)
- [Testing and closure](#testing-and-closure)
- [Research paper and interpretation](#research-paper-and-interpretation)
- [CP2 roadmap](#cp2-roadmap)
- [Third-party code and repository policy](#third-party-code-and-repository-policy)

## Project scope

CP1 implements six capabilities:

| Capability | Purpose |
| --- | --- |
| Controlled execution | Fixed simulation timestep, fixed spawn strategy, fixed Traffic Manager seed and constant ego controls |
| Telemetry | Vehicle position, orientation, speed and applied controls at every tick |
| Native recording | CARLA recorder evidence for later visual replay |
| Provenance | Software and environment details, configuration, SHA-256 artifact hashes and a self-hashed manifest |
| Reproducibility verification | Compare independent re-executions under explicit position, yaw and speed tolerances |
| Independent failure oracle | Classify collisions, lane-distance departures, near-misses and sustained lack of progress |

A consolidated baseline combines these capabilities into one experiment report.

The custom CP1 experiment uses a single vehicle driven by constant throttle, steering and braking. It does not implement a perception network, a learned driving policy or a route-following agent. That simple control isolates the measurement infrastructure before more complex scenario exploration.

## Architecture

```mermaid
flowchart TD
    A[YAML configuration] --> B[Controlled CARLA executor]
    B --> C[Per-tick ego telemetry]
    B --> D[Native CARLA recording]
    B --> E[Collision events and lane distances]
    C --> F[Independent failure oracle]
    E --> F
    C --> G[SHA-256 evidence hashes]
    D --> G
    E --> G
    F --> G
    G --> H[Provenance manifest]
    A --> I[Independent re-executions]
    C --> J[Tolerance-based trace comparison]
    I --> J
    H --> K[Consolidated baseline report]
    F --> K
    J --> K
```

The diagram describes the closure revision, which saves raw oracle inputs and hashes the oracle verdict before creating the manifest. Original archived runs have the earlier evidence layout.

The custom executor calls the CARLA Python API directly. `scenario_runner/` contains upstream ScenarioRunner code, now included as ordinary files in this repository. It was used for the initial integration experiment; the custom CP1 pipeline does not currently invoke its scenario manager.

## Repository structure

```text
.
|-- README.md                         # Project overview and results
|-- .gitignore                        # Environments, caches and local temporary files
|-- carla_validation_factory/
|   |-- config/                       # Standard, nominal, demo and baseline configurations
|   |-- src/
|   |   |-- execution/                # Controlled CARLA execution
|   |   |-- telemetry/                # Synchronized collection and CSV writing
|   |   |-- recording/                # Native recorder wrapper
|   |   |-- provenance/               # Hashing, manifests and saved oracle evidence
|   |   |-- replay/                   # Visual replay and numerical trace comparison
|   |   |-- oracle/                   # Collision sensor and independent detectors
|   |   |-- experiments/              # Baseline assembly and offline acceptance
|   |   |-- generation/               # CP2 placeholder
|   |   `-- minimization/             # CP2 placeholder
|   |-- scripts/                      # Phase runners, plotting, setup and auditing
|   |-- tests/                        # Unit, regression and offline integration tests
|   |-- data/                         # Original telemetry, recordings and run reports
|   |-- results/                      # Phase summaries, analysis figures and closure audit
|   |-- docs/                         # CP1 status and research corrections
|   |-- output/                       # PDF addendum and review bundle
|   `-- requirements*.txt             # Runtime, testing and exact environment dependencies
|-- scenario_runner/                  # Vendored upstream CARLA ScenarioRunner
|-- scripts/                          # Connection check, follow camera and frame capture
`-- results/
    |-- phase0/                       # Initial connection and ScenarioRunner logs
    `-- demo/                         # Frame gallery and 178 saved RGB images
```

For the detailed framework operating guide, see [carla_validation_factory/README.md](carla_validation_factory/README.md).

## Implementation phases

| Phase | Implementation | Recorded outcome | Evidence |
| --- | --- | --- | --- |
| 0: Environment and connection | Connect CARLA client and server; try ScenarioRunner | Connection PASS on CARLA 0.9.16. `FollowLeadingVehicle_1` ended in TIMEOUT; its collision criterion passed | [Connection log](results/phase0/carla_connection.txt), [ScenarioRunner log](results/phase0/scenario_runner_first_run.txt) |
| 1: Execution and telemetry | Run fixed controls with synchronized state capture | 300 ticks captured; selected run reports 73.33 m start-to-end displacement and 6.7096 m/s final speed | [Run summary](carla_validation_factory/results/phase1/run_summary.txt), [runner](carla_validation_factory/scripts/run_phase1.py) |
| 2: Recording and hashing | Add native recording and evidence digests | Selected recording is 1,195,502 bytes; hashes stored for telemetry, metadata and recording | [Run summary](carla_validation_factory/results/phase2/run_summary.txt), [hash inventory](carla_validation_factory/results/phase2/hashes.json) |
| 3: Provenance manifest | Bind environment, versions, configuration and evidence | Manifest self-hash verifies; original environment includes Python 3.10.1 and RTX 4060 Laptop GPU | [Run summary](carla_validation_factory/results/phase3/run_summary.txt), [manifest](carla_validation_factory/results/phase3/manifest.json) |
| 4: Reproducibility experiment E1 | Reference run plus 20 independent candidate executions | 18 PASS, 2 FAIL at the configured combined tolerances | [E1 summary](carla_validation_factory/results/phase4/e1_summary.txt), [trial data](carla_validation_factory/data/) |
| 5: Independent failure oracle | Evaluate collision, lane-distance, near-miss and stuck signals | Nominal 6 s run PASS; selected 15 s and 60 s runs FAIL with collision category | [Oracle implementation](carla_validation_factory/src/oracle/oracle.py), [results](carla_validation_factory/results/phase5/) |
| 6: Consolidated baseline | Reference evidence, provenance, oracle and three replicas | Nominal reference PASS; 3/3 replicas PASS; worst recorded position error 0.0 m | [Baseline summary](carla_validation_factory/results/phase6/baseline_summary.txt), [report](carla_validation_factory/results/phase6/baseline_report.json) |
| CP1 closure revision | Harden incomplete-evidence handling; persist oracle inputs; verify full baseline bundles | 55 tests pass; nine archived hash inventories, six manifests and two baseline reports verify | [Closure report](carla_validation_factory/results/cp1/closure_report.json), [test output](carla_validation_factory/results/cp1/pytest_output.txt) |

The phase-0 connectivity check used `Town10HD_Opt`; the principal E1 and baseline configurations use `Town01`. Individual phase logs are retained rather than treated as one uniform experiment.

## Experimental results and figures

### E1 configuration

| Parameter | Value |
| --- | --- |
| CARLA version | 0.9.16 |
| Map | Town01 |
| Ego vehicle | `vehicle.lincoln.mkz_2017` |
| Simulation timestep | 0.05 s, or 20 Hz |
| Episode | 15 s, 300 ticks |
| Traffic Manager seed | 42 |
| Constant controls | Throttle 0.5, steer 0.0, brake 0.0 |
| Candidate executions | 20, compared with one reference |
| Excluded warm-up | 20 ticks, or 1 s |
| Position tolerance | 0.50 m per compared tick |
| Yaw tolerance | 5 degrees per compared tick |
| Speed tolerance | 0.50 m/s per compared tick |
| Final-position tolerance | 1.0 m |

Source: [sim_config.yaml](carla_validation_factory/config/sim_config.yaml) and the [saved reference metadata](carla_validation_factory/data/repro_20260927_200518_ref/meta.json).

### Reproducibility summary

| Metric | Saved result |
| --- | --- |
| Candidate trials | 20 |
| PASS under combined tolerances | 18/20, or 90% |
| FAIL under combined tolerances | 2/20, or 10% |
| Identical recorded vehicle-state values at stored precision | 18/20 |
| Byte-identical telemetry CSV files | 0/20; absolute frame IDs differ |
| Largest position deviation | 0.8794 m |
| Final-position deviation in divergent trials | 0.0054 m |
| Largest speed deviation in divergent trials | 6.0421 m/s |
| Divergent-trial ticks satisfying position, yaw and speed limits together | 220/280, or 78.57% |
| Candidates with every compared position error at or below 1.0 m | 20/20 |

The divergent candidates are [trial 6](carla_validation_factory/data/repro_20260927_200518_t6/verification.json) and [trial 18](carla_validation_factory/data/repro_20260927_200518_t18/verification.json). Expanding only the position tolerance to 1.0 m does **not** imply that those runs pass the combined check: their speed deviation still exceeds its tolerance.

#### Position error over simulation ticks

![Per-tick E1 position error for matching and divergent candidate runs](carla_validation_factory/results/phase4/fig_e1_poserr.png)

The dotted line marks the 20-tick warm-up cutoff. Divergence continues after that cutoff and peaks at zero-based index 247, corresponding to 12.4 s. Its cause is unresolved. The final error is small even though intermediate deviations cause a FAIL.

#### Position-tolerance sweep

![Fraction of E1 steps within each position tolerance](carla_validation_factory/results/phase4/fig_e1_sweep.png)

| Position tolerance | Matching-state trials | Divergent trials |
| --- | --- | --- |
| 0.25 m | 100% | 60.00% |
| 0.50 m | 100% | 79.64% |
| 0.75 m | 100% | 92.86% |
| 1.00 m | 100% | 100% |
| 1.50 m | 100% | 100% |

These fractions consider position only after warm-up. The plotted values are rounded; the table uses the saved sweep values. This explains the difference between 79.64% position-only compliance and 78.57% combined compliance.

#### Distribution across all 20 candidates

![Histogram of maximum position error across 20 E1 trials](carla_validation_factory/results/phase4/fig_e1_hist.png)

Eighteen candidates have zero measured position error at the recorded precision; two have a maximum error near 0.8794 m. Telemetry is rounded to four decimal places, so this does not establish bitwise identity of internal simulator state.

### Independent failure oracle

| Selected run | Duration | Verdict | Category | Collision contacts | Maximum lane distance |
| --- | --- | --- | --- | --- | --- |
| [Nominal](carla_validation_factory/data/run_20260927_154321/oracle.json) | 6 s | PASS | nominal | 0 | 0.8075 m |
| [Straight control](carla_validation_factory/data/run_20260927_154007/oracle.json) | 15 s | FAIL | collision | 48 | 1.0876 m |
| [Extended control](carla_validation_factory/data/run_20260927_153718/oracle.json) | 60 s | FAIL | collision | 902 | 1.1856 m |

The extended run also triggers the stuck detector. Collision takes precedence in the final category. The 902 contact callbacks represent sustained guardrail contact rather than 902 independent crashes.

![Collision normal-impulse decay after first contact](carla_validation_factory/results/phase5/fig_impulse.png)

The extended run records a peak normal-impulse magnitude of **11211.8606**. The figure shows the first 40 stored contact samples, indexed by frames since first contact, on a logarithmic vertical scale. The hard initial impact is followed by smaller resting-contact impulses.

### Consolidated nominal baseline

| Field | Recorded result |
| --- | --- |
| Baseline ID | `baseline_20260927_214827` |
| Configuration | 6 s, 0.05 s timestep, throttle 0.35 |
| Oracle verdict | PASS / nominal |
| Collision contacts | 0 |
| Replica reproducibility | 3/3 PASS |
| Worst maximum position error | 0.0 m at stored precision |
| Original capability summary | 6/6 exercised |
| CARLA client / server | 0.9.16 / 0.9.16 |

See the [original baseline folder](carla_validation_factory/data/baseline_20260927_214827/) and [consolidated report](carla_validation_factory/results/phase6/baseline_report.json). The closure audit independently recomputes the original replica comparisons; the six capability flags alone are not the integrity check.

## Demo image gallery

All **178 recorded frames** are retained in the repository. The [complete demo gallery index](results/demo/README.md) links every frame in filename order.

| Early saved frame | Later guardrail view | Final saved frame |
| --- | --- | --- |
| ![Ego vehicle approaching the end of the road](results/demo/frames/frame_00216780.png) | ![Later camera view at the guardrail](results/demo/frames/frame_00218000.png) | ![Final saved camera view](results/demo/frames/frame_00220230.png) |

Frame identifiers belong to the simulator's global frame counter; they are not elapsed seconds or proof that a screenshot belongs to a particular E1 trial. Use the numerical run artifacts for experiment attribution.

## Installation

### Requirements

- Windows and 64-bit Python 3.10 for the recorded runtime configuration.
- A separately installed **CARLA 0.9.16 server** for live simulation and native replay.
- The matching CARLA Python client, NumPy, PyYAML and Matplotlib.
- pytest for automated verification.

The original experiments used Python 3.10.1 and an NVIDIA RTX 4060 Laptop GPU. The replacement local environment was verified with Python 3.10.0, CARLA client 0.9.16, NumPy 1.24.4 and pytest 8.3.5. Results are not established across different hardware and simulator releases.

### Create the project environment

From the repository root in PowerShell:

```powershell
# Replace this with your Python 3.10 executable.
& .\carla_validation_factory\scripts\setup_cp1.ps1 -PythonExe 'C:\path\to\Python310\python.exe'

# Check installed dependency compatibility.
& .\.venv-cp1\Scripts\python.exe -m pip check
```

The setup script creates or repairs `.venv-cp1`. The older `.venv` refers to another machine and should not be used. Package installation requires internet access or a local package source. Installing the Python client does not install the simulator server.

For an exact package recreation after creating a Python 3.10 environment:

```powershell
& .\.venv-cp1\Scripts\python.exe -m pip install -r carla_validation_factory\requirements-cp1-lock.txt
```

For tests and analysis without installing the CARLA client, the setup script accepts `-OfflineOnly`. This selects [requirements-offline.txt](carla_validation_factory/requirements-offline.txt); pip still needs access to the packages. Optional PDF-addendum generation uses `reportlab` in a separate document-tooling environment.

## Running the project

### 1. Verify archived evidence without a simulator

Run from the repository root:

```powershell
& .\.venv-cp1\Scripts\python.exe carla_validation_factory\scripts\close_cp1.py
```

This runs the current tests and syntax checks, validates archived integrity records, and recomputes the original E1 and baseline comparisons. It writes new audit results under `carla_validation_factory/results/cp1/` without rewriting original experiment data.

### 2. Check a live CARLA connection

Start your separately installed CARLA 0.9.16 server on `127.0.0.1:2000`, then run from the repository root:

```powershell
& .\.venv-cp1\Scripts\python.exe scripts\test_carla_connection.py
```

The fixed-control pipeline reloads the configured map. Use a dedicated simulator instance; the client and server versions must match.

### 3. Execute phases

Change into the framework directory first:

```powershell
Set-Location carla_validation_factory

# Phase 1: execution and telemetry
& ..\.venv-cp1\Scripts\python.exe scripts\run_phase1.py config\sim_config.yaml

# Phase 2: recording and evidence hashing
& ..\.venv-cp1\Scripts\python.exe scripts\run_phase2.py config\sim_config.yaml

# Phase 3: provenance manifest
& ..\.venv-cp1\Scripts\python.exe scripts\run_phase3.py config\sim_config.yaml

# Phase 4 / E1: one reference and 20 candidate re-executions
& ..\.venv-cp1\Scripts\python.exe scripts\reproduce_run.py config\sim_config.yaml

# Phase 5: nominal oracle run with sealed evidence
& ..\.venv-cp1\Scripts\python.exe scripts\run_phase5.py config\nominal_config.yaml

# Phase 6: complete nominal baseline with three replicas
& ..\.venv-cp1\Scripts\python.exe scripts\run_baseline.py config\baseline_config.yaml
```

The phase runners are incremental demonstrations; use `run_baseline.py` for the integrated pipeline. E1 exits nonzero if any candidate fails. The archived 18/20 outcome is a measurement, not a guaranteed result for a fresh execution.

Available configurations:

| Configuration | Intended use |
| --- | --- |
| [sim_config.yaml](carla_validation_factory/config/sim_config.yaml) | 15 s fixed-control experiment; 20 E1 candidates |
| [nominal_config.yaml](carla_validation_factory/config/nominal_config.yaml) | Short 6 s nominal oracle run |
| [baseline_config.yaml](carla_validation_factory/config/baseline_config.yaml) | 6 s reference plus three reproducibility replicas |
| [demo_config.yaml](carla_validation_factory/config/demo_config.yaml) | 60 s visualization run; constant controls may lead to collision |

### 4. Verify a newly generated baseline

From `carla_validation_factory`, replace the example folder with the ID printed by the baseline runner:

```powershell
$baseline = 'data\baseline_REPLACE_WITH_GENERATED_ID'
& ..\.venv-cp1\Scripts\python.exe scripts\verify_run.py "$baseline\run_ref"
& ..\.venv-cp1\Scripts\python.exe scripts\verify_baseline.py $baseline
```

For live acceptance, the nominal baseline runner and both verification commands must exit zero. Native recording replay is a separate demonstration:

```powershell
& ..\.venv-cp1\Scripts\python.exe scripts\replay_run.py "$baseline\run_ref\recording.log"
```

### 5. Watch and capture a live run

From the repository root, use separate terminals while a pipeline run is active:

```powershell
& .\.venv-cp1\Scripts\python.exe scripts\view_follow.py
& .\.venv-cp1\Scripts\python.exe scripts\capture_frames.py
```

The follow-camera script moves the spectator; the capture script attaches an RGB camera and saves every tenth frame under `results/demo/frames/`. These helpers do not tick the simulation. Map reloads can invalidate attached actors, so restart the helpers when beginning another world or run.

### 6. Reproduce the analysis plots

From `carla_validation_factory`:

```powershell
& ..\.venv-cp1\Scripts\python.exe scripts\plot_e1.py 20260927_200518
& ..\.venv-cp1\Scripts\python.exe scripts\plot_e1_hist.py 20260927_200518
& ..\.venv-cp1\Scripts\python.exe scripts\plot_impulse.py data\run_20260927_153718\oracle.json
```

These commands regenerate figures under `results/phase4/` and `results/phase5/`. The plotting code reads existing data; it does not run CARLA.

## Evidence and verification

New sealed reference runs produced by the closure revision contain:

| Artifact | Contents |
| --- | --- |
| `telemetry.csv` | Frame, simulation time, x/y/z, yaw, speed, throttle, steer and brake |
| `meta.json` | Run ID, configuration, versions and tick count |
| `recording.log` | Native CARLA recording when enabled |
| `oracle_inputs.json` | Collision events, per-tick lane distances and optional other-actor traces |
| `oracle.json` | Failure classification computed from saved inputs |
| `hashes.json` | Artifact SHA-256 digests and byte sizes |
| `manifest.json` | Environment, versions, determinism inputs, configuration, source fingerprints and evidence inventory |
| `baseline_report.json` | Baseline-level reference binding, integrity checks, oracle summary and replica results |

The baseline report lives in the parent baseline directory. Each replica has its own telemetry, metadata, oracle inputs, verification report and hash inventory. Its report and inventory are also bound into the self-hashed baseline report.

Original archived runs predate raw oracle-input persistence. Their recorded hashes and numerical comparisons verify, but missing per-tick lane-distance evidence cannot be reconstructed from the summary reports. The audit does not manufacture those inputs.

The verifier rejects empty or unequal-length traces, malformed or nonfinite state values, invalid warm-up, and inconsistent simulation timestamps. Verdicts use full-precision errors; displayed metrics are rounded.

### Oracle verdicts

| Verdict | Meaning |
| --- | --- |
| PASS | Required evidence is available and no configured failure is found |
| FAIL | Collision, lane-distance departure or stuck condition is found |
| INVALID | Evidence is empty, malformed, nonfinite or inconsistently sized |
| INCONCLUSIVE | Required collision or lane-distance evidence is missing and no known failure is observed |

Near-miss alone marks a run critical without changing its verdict to FAIL. Category precedence is collision, off-road, stuck, near-miss, nominal.

### Measurement limits

- Lane-distance detection is a distance-to-driving-lane-centre proxy, not a vehicle-footprint or road-polygon test.
- Near-miss is implemented and unit-tested but inactive in the archived single-actor runs.
- The nominal 120-tick baseline is shorter than the stuck detector's configured 140-tick observation horizon.
- Collision counts are contact callbacks, not automatically separated crash episodes.
- E1 compares new executions against a reference; it does not extract comparison telemetry from native recorder replay.
- The provenance format is custom JSON inspired by W3C PROV, not a formal PROV-DM serialization.
- Hashes detect changes relative to stored digests. They do not establish authorship or prevent replacement of a complete bundle with recomputed hashes.

## Testing and closure

The recorded closure audit reports:

| Check | Result |
| --- | --- |
| Offline test suite | 55 passed |
| Archived artifact hash inventories | 9 verified |
| Archived manifest self-hashes and evidence bindings | 6 verified |
| Archived baseline self-hashes and recomputed replica summaries | 2 verified |
| E1 recomputation | Saved metrics reproduced for all 20 candidates |

The suite covers telemetry writing, tamper detection, manifest hashing, trace tolerances, oracle detectors, incomplete-evidence regressions and full baseline orchestration with a fake simulator. That orchestration test verifies file bindings and control flow; it does not simulate vehicle physics or validate callback timing.

For the recorded test output and detailed status:

- [Automated test output](carla_validation_factory/results/cp1/pytest_output.txt)
- [JUnit report](carla_validation_factory/results/cp1/tests.xml)
- [Machine-readable closure report](carla_validation_factory/results/cp1/closure_report.json)
- [CP1 status and remaining live acceptance](carla_validation_factory/docs/CP1_STATUS.md)
- [CP1 review bundle](carla_validation_factory/output/release/CP1_review_bundle.zip) and [SHA-256 checksum](carla_validation_factory/output/release/CP1_review_bundle.sha256)

The saved bundle and audit identify the snapshot they were generated from. Later documentation changes do not rewrite that snapshot; rerun the documented audit and packaging commands to produce an updated bundle.

## Research paper and interpretation

The accompanying research work is titled **Deterministic Scenario Recording, Replay and Evidence Provenance for CARLA ScenarioRunner**. Its experimental basis is the fixed-control CP1 pipeline described here.

The repository includes [paper corrections](carla_validation_factory/docs/CP1_PAPER_CORRECTIONS.md) and a [completion and correction PDF addendum](carla_validation_factory/output/pdf/CP1_completion_and_paper_corrections.pdf). The original supplied paper is external to this repository; the addendum accompanies it rather than silently replacing it.

Use the corrected interpretation when presenting results: matching recorded state values do not mean byte-identical files, divergence peaks after warm-up, and a position-only tolerance sweep is different from the combined reproducibility verdict. The broad question of whether coverage-guided generation outperforms random testing remains for CP2.

## CP2 roadmap

The [detailed CP2 implementation and research plan](carla_validation_factory/docs/cp2/README.md)
documents the current gaps, phases 7-15, architecture, scenario domains, E2-E6
experiment protocols, resource budgets and acceptance requirements. Start there,
then use the [implementation backlog](carla_validation_factory/docs/cp2/BACKLOG.md)
to track the proposed work. These are plans, not completed CP2 functionality.

| Planned work | Status |
| --- | --- |
| Parameterized multi-actor scenarios | Planned |
| Coverage measurement | Planned |
| Random-testing baseline under a controlled budget | Planned |
| Coverage-guided scenario generation | Planned |
| Multi-actor failure and near-miss discovery | Planned |
| Delta-debugging counterexample minimization | Planned |
| Comparative experiments E2-E6 | Planned |

The `generation/` and `minimization/` packages are placeholders. Their presence does not indicate implemented CP2 functionality.

## Third-party code and repository policy

The vendored ScenarioRunner source originated from `carla-simulator/scenario_runner`, release commit `94ff3b8af752bad2b9d464ad5105868906aa34c0`. Its upstream license is retained in [scenario_runner/LICENSE](scenario_runner/LICENSE). The source is included as ordinary files so a clone contains it without submodule initialization. See its [upstream README](scenario_runner/README.md) for its separate features and dependency requirements.

Generated research outputs are intentionally tracked: telemetry, JSON reports, recordings, analysis figures, demo frames, PDFs and review bundles. Virtual environments, Python caches, local secrets and temporary working files are ignored. Local Git-history backups under `tmp/` are excluded from the repository.
