# CP2 architecture and data contracts

This design extends the existing CARLA validation factory. All new paths, interfaces and examples below are proposed CP2 work, not executable features already present. The [implementation plan](README.md) defines scope; the [experiment protocol](EXPERIMENTS.md) defines how the implementation will be evaluated.

## 1 Execution architecture

```mermaid
flowchart TD
    A[Campaign specification and frozen domains] --> B[Family scheduler]
    B --> C[Random or coverage-guided proposer]
    C --> D[Validation and duplicate check]
    D --> E[Budget ledger]
    E --> F[ScenarioRunner adapter and routed controller]
    F --> G[Multi-actor evidence]
    G --> H[Independent oracle and feature extraction]
    H --> I[Coverage tracker]
    I --> J[Corpus update]
    J --> C
    H --> K[Candidate critical cases]
    K --> L[Repeated confirmation]
    L --> M[Failure-preserving minimizer]
    M --> N[Final case verification]
    G --> O[Hashes and provenance]
    N --> O
    O --> P[Campaign results and report]
```

The campaign process owns selection, accounting and persistence. The scenario adapter owns CARLA execution through ScenarioRunner. Numerical evaluation consumes saved evidence rather than reading a live scene after cleanup. Search, confirmation and minimization have separate budgets and manifests.

## 2 Proposed modules

Paths are relative to `carla_validation_factory/`.

| Module | Responsibility | Main contract |
| --- | --- | --- |
| `src/scenarios/spec.py` | Parse, validate and canonicalize a scenario | `ScenarioSpec -> ValidatedScenario` or a typed rejection |
| `src/scenarios/catalog.py` | Resolve surveyed routes, conflict points and legal spawn regions | Versioned route key -> geometry and feasibility constraints |
| `src/scenarios/families/` | Lead-braking and crossing behavior trees | Validated scenario -> ScenarioRunner scenario instance |
| `src/controllers/basic_agent.py` | Frozen route-following ego wrapper | Frame state -> one ego control command |
| `src/execution/scenario_adapter.py` | World setup, manager lifecycle and event hooks | Scenario -> run record and artifact directory |
| `src/telemetry/multi_actor.py` | Aligned states for all required roles | Snapshot and registry -> complete role-keyed frame |
| `src/oracle/geometry.py` | Vehicle footprints, gaps and road/route measurements | Saved states and geometry -> distances and validity flags |
| `src/oracle/encounters.py` | Collision episodes and near-miss encounters | Aligned evidence -> event list with role identities |
| `src/coverage/definition.py` | Versioned input bins and behavioral feature bins | Frozen coverage definition with a stable hash |
| `src/coverage/tracker.py` | Maintain visited cells and emit per-run additions | Features -> new cells, totals and snapshots |
| `src/generation/random_search.py` | Uniform family-conditional sampling | Seeded RNG and domain -> one proposal |
| `src/generation/coverage_guided.py` | Corpus selection, mutation and exploration | Campaign state -> one proposal |
| `src/generation/corpus.py` | Store novelty-bearing valid cases | Case, features and parent -> persisted corpus entry |
| `src/experiments/campaign.py` | Budgets, ordering, resume and status | Campaign spec -> immutable attempt ledger and report |
| `src/replay/multi_actor_verifier.py` | Role-aligned numerical and event comparison | Reference and repetition -> explicit agreement measures |
| `src/minimization/` | Structural and numeric reduction | Confirmed case and predicate -> reduction record |
| `src/provenance/` | Extend existing sealing and verification | Run/campaign artifacts -> verifiable versioned manifests |

Keep the CP1 entry points and schema readers intact. Dispatch versioned readers explicitly; do not silently reinterpret a CP1 trace as a CP2 trace.

## 3 System under test and ScenarioRunner integration

Use a project wrapper around CARLA 0.9.16 BasicAgent, with a fixed route and a frozen controller configuration. Pin the matching `PythonAPI/carla/agents/` source, including navigation helpers, and record its digest. The `carla` wheel alone must not be assumed to supply the navigation source tree. ScenarioRunner's local `NpcAgent` imports `agents.navigation.basic_agent`, so this dependency must pass a real import check outside its test mocks.

The scenario schema uses m/s. BasicAgent expects km/h; convert with `target_speed_kmh = 3.6 * target_speed_mps`. Record both requested and achieved speed. Configure vehicle detection and traffic-light behavior once for the whole primary comparison. A ground-truth navigation baseline supports claims about that baseline, not camera perception or general autonomous-driving safety. These choices follow the [release BasicAgent source](https://raw.githubusercontent.com/carla-simulator/carla/0.9.16/PythonAPI/carla/agents/navigation/basic_agent.py).

The manager is the sole tick owner in the ScenarioRunner backend. The adapter must not run the CP1 `world.tick()` loop concurrently. Capture data through a documented scenario behavior/observer or bounded snapshot callback, keyed by frame, without a second tick. Keep integration in project-owned classes rather than rewriting upstream ScenarioManager. Its [release implementation](https://raw.githubusercontent.com/carla-simulator/scenario_runner/v0.9.16/srunner/scenariomanager/scenario_manager.py) already advances the synchronous world.

Do not attach the example NpcAgent's RGB camera merely to obtain BasicAgent controls if the selected wrapper does not consume camera data. A camera policy must be identical between methods; optional visualization should not silently change the main execution configuration.

## 4 Reset and timing protocol

Implement and test this sequence in the adapter:

1. Acquire exclusive use of a dedicated CARLA instance. Record host, simulator port and Traffic Manager port.
2. Resolve the map and record its OpenDRIVE digest. Apply fixed-step synchronous settings and perform a settings-preserving reload before spawning the measured scene.
3. Set and record substepping; validate `fixed_delta_seconds <= max_substep_delta_time * max_substeps`.
4. Configure synchronous Traffic Manager if used, reseed after every reload, and record all TM options. Keep hybrid physics disabled for the primary study.
5. Reset Python, NumPy, scenario, controller and Traffic Manager RNGs from separately recorded execution-seed streams. Never derive them from process-randomized Python `hash()`.
6. Batch spawn commands in deterministic role order, inspect every response, and register required actors. A failed required spawn is a spawn error, not a PASS or a failure discovery.
7. Restore frozen weather, traffic-light phases, vehicle physics and controller state; verify them from the live world.
8. Perform a fixed, logged settling interval without hazard triggers. Record readiness checks, actual starting states and any setup contact. Reject a scene that begins overlapped or colliding.
9. Start measurement, activate the scenario's event schedule, and collect frame zero followed by one complete snapshot per advanced tick.
10. At termination, finish bounded evidence collection, establish sensor completion or an explicit sensor error, stop recording, seal evidence, destroy actors and restore settings.

CARLA 0.9.16 documents a settings-preserving reload, batched commands, consistent substeps and one ticking client. Traffic Manager requires reseeding after reload. These requirements guide the proposed adapter; they do not guarantee measured bitwise reproducibility. See [synchrony and determinism](https://raw.githubusercontent.com/carla-simulator/carla/0.9.16/Docs/adv_synchrony_timestep.md) and [Traffic Manager](https://raw.githubusercontent.com/carla-simulator/carla/0.9.16/Docs/adv_traffic_manager.md).

Define CP2 measurement tick 0 at time 0, after settling. A planned horizon of N ticks produces N+1 state snapshots, including the initial state. Store actual world frame IDs separately from the relative measurement tick. Record which control advances state i to state i+1. Trigger times are integer ticks; round parameter proposals once and persist the resolved schedule. Evaluate safety events throughout measurement, without discarding the first second as a blanket warm-up.

## 5 Scenario identity and schema

Separate four identities:

- `scenario_id`: canonical semantic configuration, including resolved parameters, controller identity and domain version, but excluding run timestamps and CARLA actor IDs.
- `case_id`: scenario ID plus execution seed and environment/control-policy hashes. Exact re-execution uses this identity.
- `run_id`: unique execution attempt, including campaign, seed, method, attempt and repetition identity.
- `failure_signature`: a versioned classification of an observed mechanism; independent of incidental actor IDs and filenames.

Generation seed selects proposals. Execution seed controls the simulator setup. Repetition ID selects another execution of the same case. Record each separately. Store the repository hash algorithm rather than assuming every commit ID has 40 characters.

Illustrative schema, not an executable configuration:

```json
{
  "schema": "carla_validation_factory/scenario/v2",
  "family": "lead_brake",
  "domain_version": "pilot-v1",
  "map": "Town01",
  "route_key": "PROPOSED_SURVEYED_STRAIGHT_ROUTE",
  "ego": {
    "role": "ego",
    "blueprint": "vehicle.lincoln.mkz_2017",
    "controller": "basic_agent_0_9_16_frozen_v1",
    "target_speed_mps": 10.0
  },
  "actors": [
    {"role": "lead_0", "required": true, "target_speed_mps": 8.0, "initial_bumper_gap_m": 20.0}
  ],
  "events": [
    {"event_id": "lead_brake_0", "actor_role": "lead_0", "trigger_tick": 60, "brake": 0.7}
  ],
  "simulation": {"fixed_delta_seconds": 0.05, "horizon_ticks": 400, "settling_ticks": 40},
  "execution_seed": 42,
  "termination_policy": "fixed_horizon_v1"
}
```

The catalog resolves the lead blueprint, lane-relative position, transform, bounding box and legal lane direction; those resolved values are saved before execution. No required property may be filled from an unrecorded random default.

Validate types, finite numeric values, physical ranges, compatible events, route availability, non-overlap and trigger reachability. Reject unknown fields in frozen experiment specifications. Do not silently clamp invalid proposals into legal ones; any deliberate repair policy must be versioned, logged and used by both search methods.

## 6 Run lifecycle and early termination

Record execution status separately from the safety verdict.

| Execution status | Meaning | Coverage and failure accounting |
| --- | --- | --- |
| `COMPLETED_HORIZON` | All planned measurement ticks captured | Eligible for validated metrics |
| `COMPLETED_ROUTE` | Declared route-completion condition reached | Eligible only under the frozen termination contract |
| `COMPLETED_EVENT` | Declared terminal event reached | Eligible only when final evidence and event checks are complete |
| `INVALID_SPEC` | Domain or geometry rejection before spawning | Consumes a proposal slot; no discovery or observed coverage |
| `DUPLICATE` | Same case already proposed in this campaign | Consumes a proposal slot; no duplicate discovery |
| `SPAWN_ERROR` | Required actor cannot spawn | Infrastructure/realization issue, not controller failure |
| `SENSOR_ERROR` | Required state/event evidence unavailable | Invalid or inconclusive safety judgment |
| `TIMEOUT` | Watchdog or client deadline reached | Infrastructure outcome unless a separate validated no-progress finding exists |
| `SERVER_ERROR` | CARLA connection or process failed | Preserve partial evidence; do not label nominal |
| `INTERRUPTED` | Campaign stopped with an in-flight run | Resume policy records a new attempt or marks abandoned execution |

The primary comparison should use a fixed measurement horizon where practical, with the same post-event policy for both methods. The schema must still support legitimate terminal events. For an early valid stop, bind planned ticks, actual terminal tick, stop reason, terminal-state snapshot, scenario status and sensor-completion status. A short file alone is never evidence of legitimate termination.

Keep run validity independent of ScenarioRunner's built-in success verdict: a valid, completely recorded collision is a useful failing test. Record built-in criteria alongside the independent oracle for diagnosis. A timeout is not automatically a stuck failure, and stopping at a red light or at a completed route must not be labeled stuck merely because speed is zero.

## 7 Multi-actor evidence

Store one row per `(run_id, relative_tick, actor_role)`, or an equivalent role-keyed frame object, containing:

- World frame, simulation timestamp and measurement timestamp.
- Stable role, transient CARLA ID, type and explicit alive/present status.
- Position and orientation; world-frame velocity and acceleration.
- Vehicle dimensions, bounding-box offset and footprint orientation.
- Applied controls, route/lane identifiers and route progress where applicable.
- Required-actor membership and declared actor creation/destruction events.

Stable roles match `ego`, `lead_0`, `crossing_0` and optional backgrounds across repetitions. Actor absence is explicit; never align different roles by the order returned from `get_actors()`. Distinguish world `z` level so vehicles on an overpass are not treated as near-miss partners.

Collision evidence includes event frame, both roles if resolvable, static-object type, impulse vector/magnitude and sensor identity. Record sensor attachment, start/stop frame and callback errors. Sparse collision sensors do not send an every-frame no-collision acknowledgment; a bounded drain protocol must be validated with first/last-frame contact fixtures. If completion cannot be established, mark uncertainty rather than interpreting missing callbacks as proof of no collision. A fixed sleep is not itself a completion guarantee.

Collect all numerical oracle inputs for every execution. Main-campaign camera capture is disabled unless a fixed media policy is budgeted for both methods. Preserve all generated outputs as requested; do not hide experimental results through `.gitignore`. Measure recording volume and choose a documented retention/hosting policy before the campaign rather than discarding inconvenient runs later.

## 8 Independent oracle extensions

### Collision episodes

Keep every raw callback. Derive episodes grouped by role pair and a frozen maximum contact gap, initially 0.5 s for pilot testing. Report episode count, first contact time, peak impulse and participating roles separately from callback count. Preserve all observed categories even when the report has one primary category.

### Geometric separation and near-miss

Compute planar surface gap from oriented vehicle footprints rather than actor-centre distance. Resolve bounding-box transforms correctly and reject vertically separated pairs. Define encounter segments by actor pair, route conflict region and time interval.

A pilot near-miss rule is a non-contact encounter with surface gap at or below 1.0 m and a closing/pass-by condition; freeze an encounter duration rule after checking labeled examples. Very close parked parallel vehicles should not become critical solely from proximity. A collision in one encounter must not suppress a near-miss involving another actor elsewhere in the run.

For same-lane following, use positive longitudinal closing speed to compute `TTC = bumper_gap / closing_speed`; otherwise TTC is undefined. For crossing traffic, use conflict-zone occupancy and post-encroachment time where valid. Constant-velocity closest-approach estimates can be diagnostic features, but they are not general collision predictions. Store undefined values as explicit nullable fields, never infinity in JSON or as a fabricated zero.

### Road departure and progress

Retain CP1 lane-centre distance as a separately named proxy for comparability. A CP2 road-boundary claim requires lane-width/road geometry and vehicle-footprint reasoning plus fixtures at junctions and lane transitions. If that geometry is not reliable, label the metric lane deviation rather than claiming exact off-road detection.

Define no-progress using route displacement over a time window while progress is expected. Log signal wait, deliberate lead stop, route completion and controller intent. A no-progress detector that cannot distinguish these cases should be diagnostic rather than a primary failure metric.

### Independent validation

Build an oracle fixture set before search: nominal following, controlled rear contact, crossing pass-by without contact, parked close vehicles, overpass separation, lawful signal wait, blocked-route no-progress, missing actor state and final-tick collision. Label the set independently of search output and freeze its role in development. Record reviewer disagreement and threshold sensitivity; do not claim perfect detector accuracy from a handful of fixtures.

## 9 Coverage definition

Coverage must be defined before the main experiment, calculated from valid executions, and compared using the same definition for both methods.

**Input coverage:** for each family, discretize the declared scenario parameters into fixed bins and count visited feasible unordered feature-bin pairs. Input coverage describes explored parameter combinations, not neural/code coverage or safety completeness.

Example lead-braking pilot bins:

| Feature | Proposed edges or categories |
| --- | --- |
| Ego target speed, m/s | 6, 8, 10, 12, 14 |
| Lead target speed, m/s | 4, 6, 8, 10, 12 |
| Bumper gap, m | 8, 16, 24, 32, 40 |
| Brake trigger, s | 2, 3, 4, 5, 6 |
| Brake command | 0.3, 0.5, 0.7, 1.0 |
| Background count | 0, 1, 2, 3 |

Use left-closed/right-open intervals, with the final interval including its maximum. Define NaN, missing, out-of-domain and inactive-parameter handling explicitly. Do not create a zero-valued crossing feature for a lead-braking scenario; family-specific dimensions are distinct.

Freeze a declared feasibility catalog. Exclude cells only by documented structural/geometric constraints established before the main study; do not remove unvisited cells afterward to inflate coverage. If feasibility is unresolved, report raw visited counts and coverage over the declared catalog, not coverage over every physically possible scene.

**Behavioral coverage:** use actual outcomes independent of the input bins: route/conflict segment, interaction-relative heading, achieved closing-speed bin, minimum surface-gap bin, valid TTC/PET bin and response type. Specify a compact fixed combination, such as `(family, conflict_region, closing_bin, gap_bin, response_bin)`. Keep collision/failure signatures as separate outcome metrics rather than making a failure tautologically equal to novel coverage.

Persist feature values, visited-cell IDs, new cells, before/after totals and the coverage-definition hash. Coverage is monotone over accepted valid executions within one campaign. Do not aggregate masks with different domain, map or coverage versions. Report family-level curves before any equally weighted aggregate.

## 10 Random and coverage-guided search

Use a frozen family schedule with equal slots for the two families. Each strategy returns exactly one proposal per ledger slot; invalid and duplicate proposals consume a slot instead of receiving free replacement attempts. Both use the same domains, validation, execution controls, initial seed cases and budget. RNG streams are separate so variable generator draws cannot shift simulator execution seeds.

Random search samples independently and uniformly within the family domain: continuous parameters uniformly over their allowed intervals and categorical choices uniformly over allowed categories. State the distribution explicitly; uniform over bins and uniform over physical intervals are different baselines.

The proposed guided algorithm is intentionally simple:

```text
for each scheduled proposal slot:
    if the common initial corpus is not complete:
        use that slot's shared initial case
    else with probability 0.20, or if no valid family corpus exists:
        sample a fresh family-conditional uniform case
    else:
        select a corpus parent using frozen inverse cell-frequency weighting
        mutate one or two active parameters using a recorded mutation operator
    validate and check duplicates; log rejected proposals without free replacement
    execute eligible cases using the predetermined execution-seed stream
    judge saved evidence and extract features
    update coverage only for eligible complete evidence
    retain a corpus entry if it adds input or behavioral coverage
    save the proposal, parent, operator, RNG state and all accounting
```

For a concrete pilot policy, set each parent's unnormalized weight to `0.01 + 0.5 * mean_input_rarity + 0.5 * mean_behavior_rarity`, where a cell's rarity is `1 / (1 + valid_run_visit_count)`. Count each cell once per valid run, average separately over that parent's input and behavior cell sets, and normalize weights within the scheduled family. In the input-only ablation, use `0.01 + mean_input_rarity` and retain cases only for input novelty. Version this formula and use deterministic tie-breaking.

For mutation, choose one parameter with probability 0.75 and two with probability 0.25, then select mutable active parameters uniformly without replacement. Perturb a numeric value by zero-mean Gaussian noise with standard deviation 0.15 times its domain width; an out-of-range result consumes an invalid proposal instead of being clipped. For a categorical field choose a different allowed category uniformly. A changed optional-background count deterministically resolves the corresponding actor roles and geometry. These are pilot settings to freeze after E2, not established optimal choices.

Do not silently expand the domain. The first 10 proposals, five per family, are shared within each paired seed and count toward both methods' budgets. Retain critical evidence even when it adds no coverage; the critical-case archive is distinct from the novelty corpus.

The primary guided method rewards coverage novelty, not hidden oracle failure outcomes. A severity-biased reward may be evaluated later as a separately named method. Confirmation and minimization results must not feed back into a main discovery campaign; they would change its information budget.

## 11 Corpus and campaign state

Each corpus record contains case identity, parent identity, mutation, canonical parameters, execution policy, coverage contributions, evidence-manifest hash and creation attempt. The corpus is a set of reproducible inputs, not just screenshots of collisions.

The campaign ledger is append-only and records proposal ordinal, family, method, generation seed, execution seed, spec hash, validation result, status, runtime components, tick count, oracle completeness, failure signature, coverage additions, artifact path and retry linkage. Write checkpoints atomically. A resumed campaign restores RNGs, corpus, coverage and used budget; it does not restart from the latest unverified folder name.

Exact deduplication uses case identity within a campaign. Failure-signature grouping is separate from input deduplication. Do not count independent repetitions of the same case as new discoveries. Register incomplete runs before restarting and keep all consumed simulator calls in accounting.

## 12 Re-execution and event agreement

Freeze saved scenarios before confirmation. Re-execution does not rerun the generator. Match actor roles, measurement times and frame completeness, then compare position, yaw and speed for all required actors. Use CP1 tolerances as initial pilot values, not as a justification for changing limits after observing CP2 failures.

Record three outputs: strict complete-trace agreement, terminal/event agreement, and oracle-mechanism agreement. A collision may reproduce even when a trajectory falls outside a strict tolerance; report both. Conversely, close trajectories do not excuse a different collision partner or missing near-miss.

For unequal legitimate terminal lengths, retain a diagnostic common-prefix comparison plus terminal-time difference, but do not call it strict complete-trace PASS. The primary fixed-horizon study avoids treating overlapping prefixes as complete runs. Require matching declared terminal conditions and a frozen event-time tolerance for event-level agreement; start by testing a two-tick tolerance in the pilot.

## 13 Failure-preserving minimization

Minimize a saved, stable, confirmed case. Freeze the controller, required route/conflict geometry, execution seed, oracle version and target signature. A target signature includes family, failure category, involved semantic roles and coarse mechanism/region. A reduced car-to-car collision must not be replaced by an unrelated guardrail collision merely because both verdicts are FAIL.

Apply these stages in order:

1. Remove optional background actors using ddmin-style subset/complement tests.
2. Remove optional actions or context events while keeping mandatory interaction preconditions.
3. Shorten the observation horizon, retaining the target event and a fixed post-event buffer.
4. Move numeric values toward declared simpler nominal values using bounded coordinate search.
5. Recheck all allowed single structural removals if claiming structural 1-minimality.

Numeric simplification is not globally optimal; failure is not necessarily monotone in gap, trigger time or speed. Do not use unchecked binary search or call the result the smallest possible scenario. Report a locally reduced case and the operators tested. If the call budget ends first, report budget-limited reduction rather than 1-minimality.

Use an explicit lexicographic complexity vector `(optional_actor_count, optional_event_count, horizon_ticks, normalized_distance_from_nominal)`. Keep the source configuration if no accepted reduction exists. Record actor/event reduction, horizon reduction and numeric change separately; one weighted score can hide tradeoffs.

For each proposed reduction, the predicate returns `PRESERVES`, `DOES_NOT_PRESERVE` or `UNRESOLVED`, with reason and evidence. Invalid geometry, missing data and infrastructure errors are unresolved, not proof that a component is necessary. Cache repeated observations using the full candidate, execution policy and oracle hash; never turn one cached stochastic success into proof of a stable failure.

The planned minimization cohort requires five out of five source re-executions to preserve the mechanism. Screening can stop early on the first non-preserving execution, but an accepted intermediate candidate needs three out of three fresh repetitions; the final candidate needs five out of five fresh repetitions. Count all calls. These empirical stability gates do not prove a true failure probability of 1.

The structural algorithm follows delta debugging's reduction principle; its guarantee is conditional on the tested predicate and available operations. See [the original authors' delta debugging overview](https://www.st.cs.uni-saarland.de/dd/).

## 14 Evidence bundle and proposed entry points

Proposed artifacts include `scenario.json`, `resolved_scene.json`, `actor_registry.json`, `actors.csv`, `controls.csv`, `events.jsonl`, `termination.json`, `sensor_health.json`, `oracle.json`, `features.json`, `coverage_delta.json`, `hashes.json` and `manifest.json`. Include `recording.log` under the frozen recording policy. Store run status and partial evidence even for execution errors; distinguish a valid case bundle from a diagnostic incomplete-run bundle.

A campaign contains its frozen specification, dependency and source snapshots, attempt ledger, coverage checkpoints, corpus, linked run manifests and campaign report. A minimized case links its original case, every candidate assessment, complexity values, predicate definition and final confirmation runs.

Record parent repository commit and object format, upstream ScenarioRunner release ID, actual vendored file digests, BasicAgent source digests, package lock, OpenDRIVE digest, controller options, seeds, world/physics/TM settings, recording policy and oracle/coverage versions. This is required even when the main repository is clean; `git -C` cannot establish a separate vendor origin after vendoring.

Suggested future CLI entry points are `validate_scenario.py`, `run_scenario.py`, `run_campaign.py`, `confirm_case.py`, `minimize_case.py`, `analyze_cp2.py` and `verify_cp2.py`. They are not present or runnable yet. Each needs help text, deterministic config resolution, explicit output paths and nonzero exit status for invalid/incomplete acceptance. Discovery of an expected critical event should be represented in the report rather than confused with a broken campaign process.

## 15 Primary technical references

- [CARLA 0.9.16 synchrony, timestep and determinism](https://raw.githubusercontent.com/carla-simulator/carla/0.9.16/Docs/adv_synchrony_timestep.md)
- [CARLA 0.9.16 Traffic Manager](https://raw.githubusercontent.com/carla-simulator/carla/0.9.16/Docs/adv_traffic_manager.md)
- [CARLA 0.9.16 BasicAgent source](https://raw.githubusercontent.com/carla-simulator/carla/0.9.16/PythonAPI/carla/agents/navigation/basic_agent.py)
- [ScenarioRunner 0.9.16 ScenarioManager source](https://raw.githubusercontent.com/carla-simulator/scenario_runner/v0.9.16/srunner/scenariomanager/scenario_manager.py)
- Local pinned scenario tutorial: [creating_new_scenario.md](../../../scenario_runner/Docs/creating_new_scenario.md)
- [Zeller and Hildebrandt delta debugging overview and original paper links](https://www.st.cs.uni-saarland.de/dd/)

The search policy, pilot parameter ranges, coverage definitions, budgets and acceptance thresholds in this plan are project design proposals. These references establish the underlying APIs and reduction concept, not experimental support for the proposed settings.
