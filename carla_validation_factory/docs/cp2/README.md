# CP2 implementation and research plan

CP2 turns the CP1 evidence pipeline into a scenario exploration system. It must generate valid interacting traffic scenarios, measure what has been exercised, compare coverage-guided search with random search under the same budget, reproduce its findings, and simplify selected failures without changing what failed.

The implementation and evaluation plan was drafted on 1 December 2026. The reports below record the measured engineering milestones through Phase 13. The E2-E6 protocol describes the remaining research evaluation.

## Measured phase results

| Phase | Verified engineering result |
| --- | --- |
| 1–6 · CP1 | Archived E1 passed 18 of 20 trials. The fresh live baseline passed all three replicas with a worst maximum position error of 0.0779 m. [CP1 phase results](../CP1_STATUS.md) |
| 7 · Execution foundation | Two actor-free Town01 smoke runs used a 0.05 s step and restored the original world settings. [Phase 7 report](../../results/cp2/phase7/Phase_07_Report.md) |
| 8 · Route execution | Both solo runs reached the route arrival condition at 12.05 s. Later engineering runs exercised lead braking and crossing traffic. [Phase 8 report](../../results/cp2/phase8/Phase_08_Report.md) |
| 9 · Multi-actor evidence | Five live lead-braking runs completed. Their measured minimum gaps ranged from 2.583 to 3.314 m. [Phase 9 report](../../results/cp2/phase9/Phase_09_Report.md) |
| 10 · Coverage pilot | The lead-braking preview observed 19 of 144 declared input pairs and two behavior cells. The crossing variants measured +4.40 s and +1.55 s arrival offsets. [Phase 10 report](../../results/cp2/phase10/Phase_10_Pilot.md) |
| 11 · Search and campaign management | Ten live campaign runs completed with zero retries. All six labeled collision controls passed. [Phase 11 report](PHASE11.md) |
| 12 · Saved-case confirmation | Ten live repeats completed. Six passed strict trajectory comparison and all ten matched fixture event timing exactly. Collision agreement remained unresolved. [Phase 12 report](PHASE12.md) |
| 13 · Counterexample minimization | The offline fixture reduced from 100 to 38 ticks. The live CARLA fixture reduced from 120 to 91 ticks. Both preserved their targets in all five final checks. Formal E5 remains open. [Phase 13 report](PHASE13.md) |

Formal E2 acceptance remains open. The campaign runs earned zero accepted coverage. First- and last-tick callback validation in the campaign runners, the feasible two-family coverage and signature freeze, and the 300-proposal paired pilot remain pending.

## Planning documents

| Document | What it answers |
| --- | --- |
| [Architecture and data contracts](ARCHITECTURE.md) | What modules to build, their interfaces, scenario definitions, coverage, evidence and minimization |
| [Experiment protocol](EXPERIMENTS.md) | How to run E2-E6, allocate budgets, measure outcomes and analyze results |
| [Implementation backlog](BACKLOG.md) | Ordered work items, dependencies, acceptance evidence and completion checklist |

The plan belongs to the existing repository documentation. It does not modify CP1 algorithms or original experiment artifacts.

Research commitment source: the supplied five-page paper `Carla_deplagrised.pdf`, sections III, IX and X, together with the repository's [CP1 paper corrections](../CP1_PAPER_CORRECTIONS.md). The original PDF is external to this repository.

## 1 Research objective

The primary question is whether coverage-guided scenario exploration discovers a broader set of critical interactions than uniform random sampling within an identical scenario domain and execution budget. The supporting questions are whether those findings can be re-executed consistently and whether they can be reduced to simpler scenarios while preserving their failure mechanism.

These are three separate measurements. A search algorithm need not improve simulator reproducibility; reproducibility comes from execution controls and is measured independently. More coverage does not automatically imply more failures, and more collision callbacks do not imply more unique failures. CP2 is successful as a research checkpoint when it implements and evaluates the methods correctly, even if guided search does not outperform random search.

Use the term critical scenario for a valid execution containing a failure or near-miss under the frozen oracle. Use controller defect only when additional investigation establishes that interpretation. An intentionally impossible encounter can demonstrate scenario discovery without establishing an avoidable controller bug.

## 2 What CP1 provides

| Existing component | Reuse in CP2 | Required extension |
| --- | --- | --- |
| [Executor](../../src/execution/executor.py) | Timing, recorder lifecycle and cleanup structure | Multiple actors, routed ego, event scheduling, complete reset protocol and one tick owner |
| [Telemetry collector](../../src/telemetry/collector.py) | Per-tick state collection pattern | Stable actor roles, velocities, bounding boxes, route progress and common frame alignment |
| [Collision sensor](../../src/oracle/collision_sensor.py) | Collision evidence | Sensor health, callback draining, semantic actor mapping and collision episodes |
| [Oracle](../../src/oracle/oracle.py) | Offline functions and explicit invalid evidence handling | Geometry-aware distance, meaningful no-progress semantics, encounter-based near-miss and category-specific inputs |
| [Evidence sealing](../../src/provenance/evidence.py) | Saved oracle inputs and evidence hashes | Versioned multi-actor schema, declared early termination, run status and source dependency hashes |
| [Trace verifier](../../src/replay/verifier.py) | Position, yaw and speed comparison | All required actor roles, scenario triggers, terminal-event agreement and explicit overlap rules |
| [Baseline verification](../../src/experiments/acceptance.py) | Offline acceptance checks | Campaign and minimized-case bundle validation |
| Vendored ScenarioRunner | Scenario classes, behavior trees and manager | A thin project-owned adapter with observation and controller integration |
| Existing CP1 data | Historical reference | Keep immutable; generate new CP2 data under a separate namespace |

The current engineering implementation includes multi-actor fixtures, versioned coverage extraction, seeded random and guided search, and a budgeted SQLite campaign ledger. The evidence above covers the engineering smoke campaign. Confirmation and minimization are later research milestones.

The archived CP1 audit reports 55 passing tests, nine valid hash inventories, six manifests and two baseline reports. E1 has 18/20 PASS at its combined tolerances. Two candidates have peak position error 0.8794 m after warm-up, and peak speed error 6.0421 m/s. These observations motivate confirmation of CP2 findings rather than assuming one discovery run is reproducible. See [CP1 status](../CP1_STATUS.md) and [closure evidence](../../results/cp1/closure_report.json).

## 3 Entry requirements before CP2 campaigns

These are prerequisites to producing new scientific results, not a request to rewrite historical CP1 evidence.

1. Run the revised CP1 nominal baseline, both offline verification commands and native replay on a live CARLA 0.9.16 server. Store the new evidence separately. The existing closure report records that this live acceptance was not performed.
2. Create a separate `.venv-cp2` and lock its working dependencies. Preserve `.venv-cp1`. ScenarioRunner and BasicAgent need dependencies and source modules beyond the current CP1 requirements.
3. Establish a reset sequence that applies synchronous fixed-step settings before the reproducibility reload. Explicitly record substeps, traffic-light state, weather, map, actor ordering and controller state. The current executor loads the world before `_enable_sync()`.
4. Give exactly one component ownership of world advancement. ScenarioRunner's manager already ticks the synchronous world; the CP1 executor loop cannot tick alongside it.
5. Introduce a run lifecycle and a version-2 evidence schema. CP1's `rejudge_run()` requires a full `duration / dt` trace. CP2 must distinguish a legitimate early scenario ending from a truncated or crashed run without weakening CP1 validation.
6. Correct vendored provenance. `git -C scenario_runner rev-parse HEAD` now returns the parent repository commit, not an independent upstream ScenarioRunner commit. Record upstream release identity explicitly and hash the vendored files. Also record the repository object format; current project commit IDs use SHA-256, while the upstream release ID uses SHA-1.
7. Verify no-nuisance nominal driving: the ego follows the chosen route, observes the chosen signal policy, and completes the route without another actor. A constant-steer drive into a guardrail is not an adequate CP2 system under test.

The new reset protocol is motivated by CARLA's version-specific determinism guidance. It is not evidence that initialization caused CP1's observed divergence; that cause remains unresolved. See the technical references in [Architecture](ARCHITECTURE.md#15-primary-technical-references).

## 4 Core scope and optional scope

### Required core

| Area | Required CP2 implementation |
| --- | --- |
| System under test | One frozen CARLA BasicAgent-based route-following baseline, with configuration and source recorded |
| Scenario execution | ScenarioRunner Python scenario integration through a project adapter |
| Scenario families | Lead vehicle braking and crossing vehicle interaction |
| Map | Town01 initially, with surveyed routes and conflict points |
| Parameterization | Speeds, initial spacing, trigger timing, braking strength and optional background actors |
| Coverage | Fixed input-bin pair coverage plus separately reported behavioral interaction coverage |
| Search | Uniform random baseline and explicit coverage-guided mutation strategy |
| Corpus | Valid cases retained by coverage novelty, with parentage and deterministic tie-breaking |
| Failure evidence | Time-aligned multi-actor traces, collision episodes, geometry and independent oracle |
| Confirmation | Repeat selected discoveries and report both trace agreement and outcome agreement |
| Minimization | Actor/event reduction, horizon reduction and bounded numeric simplification |
| Evaluation | Predefined E2-E6 protocols, equal budgets, independent campaign seeds and uncertainty |
| Delivery | Replayable cases, auditable campaign data, plots, updated paper and a CP2 completion report |

BasicAgent is a classical baseline that consumes simulator state. It does not demonstrate performance of a learned perception stack. Its behavior and limitations must be stated, including treatment of traffic controls; do not evaluate stop-sign compliance as a feature the baseline does not implement.

### Optional after the core is stable

Add a cut-in family only after identifying a valid multi-lane map segment. Add pedestrians, a second map, weather variation, a second controller, richer traffic, search ablations and broader robustness checks as distinct extensions. Do not vary all of these in the first controlled comparison.

Training a neural driving model, implementing a full OpenSCENARIO 2.0 toolchain, creating a dashboard, distributed simulation and formal PROV serialization are outside the required core. They are not needed to answer the checkpoint's research question.

## 5 Scenario families and initial domains

These are pilot ranges, not proven feasible or safe boundaries. Freeze final ranges after map validation and E2, before collecting the main comparative data.

| Family | Interaction | Initial pilot parameters | Validity constraints |
| --- | --- | --- | --- |
| Lead vehicle braking | Ego follows a lead vehicle that brakes after a scheduled trigger | Ego target 6-14 m/s; lead target 4-12 m/s; bumper gap 8-40 m; brake trigger 2-6 s after the measurement start; brake command 0.3-1.0 | Same directed lane; initial footprints disjoint; enough route length; trigger attainable; actual start speeds recorded |
| Crossing vehicle | Ego and another vehicle approach a surveyed junction conflict point | Ego target 6-12 m/s; crossing target 3-10 m/s; planned arrival offset -3 to +3 s; approach distances derived from route geometry | Paths really intersect; documented signal/right-of-way policy; no initial overlap; actors cannot teleport into the conflict zone |
| Optional background | Non-primary vehicles create removable context | 0-3 extra vehicles within map-valid spawn zones | No overlaps or spawn blockage; stable roles and deterministic routes |

Use explicit units everywhere. BasicAgent takes target speed in km/h, so the adapter converts from the scenario's m/s exactly once. A requested speed is not proof of achieved speed; settle the scene and record measured velocities at measurement start.

Start with a fixed weather preset and fixed traffic-light phase per route. Treat weather and signal phase as frozen controls until a dedicated extension varies them. Analyze whether an encounter is plausibly avoidable using declared heuristic margins; report that annotation without claiming formal collision avoidability.

## 6 CP2 phases and completion gates

| Phase | Build | Gate to pass before continuing |
| --- | --- | --- |
| 7 Foundation and contracts | Live smoke, environment, reset protocol, dependency provenance and schema v2 | New evidence verifies; invalid and legitimate short runs remain distinguishable |
| 8 Parameterized interactions | ScenarioRunner adapter, routed ego, map catalog and two scenario families | Each family has map-valid nominal and deliberately hazardous fixtures; no second tick source |
| 9 Multi-actor evidence and oracle | Role-aligned traces, geometry, collision episodes, encounter checks and offline judgment | Live recorded fixtures rejudge identically offline; missing actor evidence is not PASS |
| 10 Coverage and corpus | Fixed bins, feasible denominator, feature extraction and corpus storage | Synthetic expected bins match; coverage is monotone and its definition is versioned |
| 11 Search and campaign runner | Random and guided strategies, budget ledger, restart/resume and deduplication | Same controls and budgets; no discovery information shared across independent campaigns |
| 12 Confirmation and reproducibility | Fixed saved scenarios, repeat runner and multi-actor comparison | Selected findings have reported trace and outcome consistency across repeated executions |
| 13 Counterexample minimization | Failure predicate, reduction operators, cache and final validation | Reduced cases preserve the declared interaction mechanism and pass evidence verification |
| 14 Controlled experiments | E2-E6, statistical analysis, resource accounting and plots | All planned results, exclusions, unsuccessful searches and uncertainty are reported |
| 15 CP2 closure | Independent rerun, evidence index, demo and paper update | Completion checklist is satisfied by artifacts, not merely by code presence |

The [backlog](BACKLOG.md) breaks these phases into implementable tasks. No new CP2 runtime code is introduced by these planning documents.

## 7 What a completed demonstration should show

A reviewer should be able to select a scenario family, inspect its parameter domain, run both search methods under a recorded budget, view input and behavioral coverage curves, open a critical case's traces and oracle report, re-execute that saved case, and compare it with a smaller failure-preserving version. The numerical findings should come from sealed artifacts; videos illustrate those findings.

The main figures should show coverage versus attempted test count, distinct critical signatures versus test count, first-critical-event discovery with censored no-discovery campaigns, valid-run yield, confirmation consistency, original-versus-minimized complexity and minimization cost. A table should list representative cases with links to full evidence.

## 8 Proposed effort and resource plan

Plan by dependency gates rather than fixed dates. A reasonable initial allocation is 4-6 working days for phases 7-8, 3-5 for phase 9, 3-5 for phases 10-11, 4-6 for phases 12-13, and 5-8 for experiments and reporting. That is approximately 19-30 focused working days for an experienced implementer, excluding waiting for simulator access and external review. It is an estimate to revise after the first two live fixtures, not a delivery promise.

The proposed main discovery study is 10 paired campaign seeds x 2 methods x 100 attempted proposals = 2,000 proposals across the two core families. A 300-proposal pilot comes first. Confirmation, minimization, regression and ablation runs are additional; see [experiment budgets](EXPERIMENTS.md#4-budget-and-resource-plan).

Measure wall-clock cost and artifact size in the pilot. Compute:

```text
campaign wall time = setup + reset/spawn + control/ticking + capture + sealing + recovery
estimated total wall time = total expected simulator calls x observed mean call cost
disk requirement = calls x mean retained evidence bytes + selected media + safety margin
```

For illustration, 2,000 runs at 20 simulated seconds each represent 11.1 simulated hours. They do not imply 11.1 wall-clock hours; world resets, hardware throughput and failures change that substantially. Reserve confirmation and minimization capacity before starting the main campaign.

## 9 Immediate next actions

1. Complete the live CP1 smoke on a dedicated simulator and record the result.
2. Lock the CP2 environment and matching BasicAgent source; validate imports without using ScenarioRunner's test mocks.
3. Freeze scenario schema, actor roles, run lifecycle and the ScenarioRunner tick-ownership contract.
4. Survey one straight route and one intersection route in Town01.
5. Build one nominal and one hazardous lead-braking fixture, saving every oracle input.
6. Confirm those saved fixtures can be judged offline and re-executed with consistent role alignment.

Do these before implementing sophisticated search. A search algorithm amplifies the validity of its executor and measurements; it cannot repair them.

## 10 CP2 completion definition

CP2 is complete when both core families work through the genuine scenario adapter; coverage and random/guided search run under auditable equal budgets; E2-E6 produce results under the frozen protocol; selected discoveries are confirmed; eligible cases are minimized with mechanism retention and bounded cost; every presented artifact verifies; and the final report states both findings and limitations accurately.

The research may produce positive, mixed or null comparative results. Completion does not require fabricating a near-miss, manufacturing a controller defect, or tuning the evaluation after seeing which method wins. If no qualifying phenomenon or stable minimization case is found within the declared budget, report that result and narrow the claim.
