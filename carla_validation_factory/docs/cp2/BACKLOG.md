# CP2 implementation backlog and acceptance

All tasks below start as not implemented. This checklist is the execution companion to the [CP2 plan](README.md), [architecture](ARCHITECTURE.md) and [experiment protocol](EXPERIMENTS.md). A checked box must link to implementation or evidence; writing this plan does not complete a task.

P0 means an entry blocker for valid CP2 results. P1 means required core work. P2 means optional extension. Dependencies refer to task IDs, not people; ownership can be assigned when the implementation team starts.

## 1 Phase 7 foundation and contracts

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-01 | P0 | Complete a new live CP1 baseline and native recorder demonstration | None | Reference plus three replica artifacts; both existing verification commands exit zero; recorded replay observation |
| [ ] | CP2-02 | P0 | Create and lock a separate CP2 environment | None | CARLA, ScenarioRunner and matching BasicAgent imports pass; package compatibility check and source identities recorded |
| [ ] | CP2-03 | P0 | Define scenario schema, units, identities and lifecycle v2 | None | Valid/invalid examples; tests for canonical IDs, NaN, missing roles, unknown fields and terminal statuses |
| [ ] | CP2-04 | P0 | Record correct vendor and repository provenance | CP2-02 | Explicit upstream release ID plus vendored file hashes; parent commit and object format; BasicAgent and map fingerprints |
| [ ] | CP2-05 | P0 | Build reset, seed and single-tick-owner adapter contract | CP2-01, CP2-02, CP2-03 | Repeated setup tests; settings verified after reload; no second world tick source; settings restored after exceptions |
| [ ] | CP2-06 | P0 | Define evidence-v2 completeness and valid early termination | CP2-03 | Full, legitimate short and truncated traces are distinguished; CP1 short-trace rejection remains unchanged |

Do not weaken existing guards to accommodate CP2. New schema dispatch and explicit termination records are required. Preserve the CP1 environment and original artifacts.

## 2 Phase 8 scenario execution and controller

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-07 | P0 | Survey and version Town01 straight and junction routes | CP2-02, CP2-03 | Lane IDs/directions, route geometry, conflict zones, legal spawn regions, OpenDRIVE digest and screenshots |
| [ ] | CP2-08 | P0 | Implement the frozen BasicAgent ego wrapper | CP2-02, CP2-05, CP2-07 | Unit conversion test; route completion without other actors; controller settings and achieved speeds recorded |
| [ ] | CP2-09 | P1 | Implement ScenarioRunner lifecycle adapter | CP2-05, CP2-06, CP2-08 | Manager-controlled run; complete observer data; built-in criteria saved separately; cleanup and watchdog tests |
| [ ] | CP2-10 | P1 | Implement lead-braking family and parameter resolution | CP2-03, CP2-07, CP2-09 | Nominal and hazardous live fixtures; non-overlap checks; correct speed, gap and brake-trigger behavior |
| [ ] | CP2-11 | P1 | Implement crossing family and conflict timing | CP2-03, CP2-07, CP2-09 | Intersecting routes; recorded traffic-control policy; nominal and hazardous fixtures with no teleportation |
| [ ] | CP2-12 | P1 | Add optional background actors and event validity | CP2-10, CP2-11 | Required/optional roles explicit; 0-3 legal backgrounds; no unexplained actor loss or spawn overlap |

Start with lead braking, then crossing traffic. Do not add pedestrians and cut-ins before these families can be executed, recorded and judged correctly. A nominal run that hits scenery without an adversary blocks the controller/route gate.

## 3 Phase 9 multi-actor evidence and judgment

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-13 | P0 | Implement stable actor registry and common-frame capture | CP2-06, CP2-09 | Role-aligned positions, velocities, controls and presence; frame-0 and final-state coverage; explicit missing actor errors |
| [ ] | CP2-14 | P0 | Implement sensor-health and callback completion policy | CP2-09, CP2-13 | Collision at first/last measured ticks detected; stop/drain errors and timeout uncertainty recorded |
| [ ] | CP2-15 | P1 | Compute footprints, surface gap and conflict features | CP2-07, CP2-13 | Synthetic tests for rotated boxes, offsets, vertical separation, non-closing TTC and conflict occupancy |
| [ ] | CP2-16 | P1 | Derive collision episodes and encounter-level near-miss | CP2-14, CP2-15 | Callback versus episode counts; parked proximity negative fixture; independent encounters not globally suppressed |
| [ ] | CP2-17 | P1 | Make road/progress checks context aware | CP2-07, CP2-13 | Lawful signal wait and route completion are not automatically stuck; lane proxy named accurately |
| [ ] | CP2-18 | P0 | Seal complete v2 run evidence and rejudge it offline | CP2-04, CP2-06, CP2-13, CP2-16, CP2-17 | Saved traces alone reproduce oracle results; state, inputs, verdict, health and termination files are hash-bound |
| [ ] | CP2-19 | P0 | Finish E2 correctness fixtures and engineering smoke | CP2-10, CP2-11, CP2-12, CP2-18 | Fixture-label table; unresolved cases; measured runtime/storage for live fixtures; development changes recorded |

When a detector cannot be supported by reliable geometry or context, keep it diagnostic and narrow the claim. Do not mark missing evidence PASS to keep a campaign running.

## 4 Phase 10 coverage and corpus

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-20 | P1 | Define and version input bins and feasible cell catalog | CP2-03, CP2-07 | Boundary cases, final-edge inclusion, inactive features and infeasible cells documented |
| [ ] | CP2-21 | P1 | Define independent behavioral feature cells | CP2-15, CP2-16, CP2-17 | Features extracted from saved traces; no actor IDs or unbounded coordinates in cell identities |
| [ ] | CP2-22 | P1 | Implement coverage tracker and persisted deltas | CP2-18, CP2-20, CP2-21 | Known synthetic counts; monotone accumulation; invalid evidence contributes no observed cells; incompatible versions cannot merge |
| [ ] | CP2-23 | P1 | Implement corpus records and case deduplication | CP2-03, CP2-22 | Parentage, novelty and evidence bindings saved; duplicate handling distinct from failure-signature grouping |
| [ ] | CP2-24 | P1 | Define frozen critical signature grouping | CP2-16, CP2-19 | Semantic role/region/type groups; coarse sensitivity grouping; repeated contacts do not inflate discovery count |

Coverage is an experimental definition, not just a percentage added to the report. Record a fixed denominator and explain what 100% means within that catalog. Do not change bins after observing which method wins.

## 5 Phase 11 search and campaign management

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-25 | P1 | Implement family-conditional uniform random search | CP2-03, CP2-20 | Seeded repeatability; explicit continuous/categorical distributions; each call returns one logged proposal |
| [ ] | CP2-26 | P1 | Implement coverage-guided mutation search | CP2-22, CP2-23, CP2-25 | Frozen selection/mutation policy; recorded parent/operator; 20% uniform exploration; no hidden severity reward |
| [ ] | CP2-27 | P0 | Implement campaign specification and immutable attempt ledger | CP2-18, CP2-24, CP2-25 | Every proposal/status/call accounted for; independent RNG streams; matched family schedule and seed derivation |
| [ ] | CP2-28 | P0 | Implement budget, timeout and bounded retry policy | CP2-27 | Invalid/duplicate slots charged; retries separately capped; actual ticks/time/storage recorded |
| [ ] | CP2-29 | P1 | Implement restart/resume and atomic checkpoints | CP2-23, CP2-26, CP2-28 | Interrupted/resumed synthetic campaign matches uninterrupted decisions; no lost calls or duplicate credit |
| [ ] | CP2-30 | P0 | Run the 300-proposal E2 pilot and freeze E3 | CP2-19, CP2-24, CP2-26, CP2-29 | Actual methods evaluated in pilot; protocol hash, domains, bins, controller, seeds, budgets, recording and statistics finalized before E3 |

E2 has two gates: correctness fixtures at CP2-19 and the actual search-method pilot at CP2-30. The latter waits for coverage, both generators and the campaign runner. Early ad hoc scene trials are engineering work, not the frozen search comparison.

The Phase 11 engineering entry point is [run_cp2_campaign.py](../../scripts/run_cp2_campaign.py).
It uses a dedicated local CARLA 0.9.16 server, the verified lead-braking route, and a pre-screened crossing survey index.
Each campaign directory holds the SQLite ledger, worker logs, and hash-bound run artifacts. The first proposal in each family requests an annotated chase video under its call directory.
The [manual run procedure](PHASE11.md) covers the live smoke check, video evidence and the prerequisites for starting the E2 comparison.

## 6 Phase 12 confirmation and replay

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [x] | CP2-31 | P1 | Implement required-role multi-actor trace comparison | CP2-06, CP2-13 | Ego and adversary states checked; event timing reported; unequal terminal lengths cannot become strict full-trace PASS |
| [x] | CP2-32 | P1 | Implement saved-case re-execution and confirmation | CP2-18, CP2-24, CP2-31 | Generator bypassed; five fresh repetitions; trace, event and mechanism outputs separated; unresolved status supported |
| [ ] | CP2-33 | P1 | Freeze balanced case-selection and control rules | CP2-24, CP2-30 | Seeded selection by family/signature; no preferred repeatability selection; quota shortfalls reported |
| [x] | CP2-34 | P1 | Bind confirmation and visual replay artifacts | CP2-32, CP2-33 | Source scenario and execution seed linked; recordings/camera metadata identify exact cases |

The engineering checks for CP2-31, CP2-32, and CP2-34 were verified on two saved cases with five repetitions each. CP2-33 and formal E4 confirmation remain open. [Measured results](PHASE12.md#measured-results)

Confirmations measure repeatability of saved inputs. Changing the execution seed is a different robustness question. Preserve discoveries that fail confirmation; those failures are part of the scientific result.

## 7 Phase 13 counterexample minimization

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-35 | P0 | Implement the mechanism-preserving predicate | CP2-24, CP2-32 | Same roles, category and coarse mechanism retained; unrelated guardrail collision rejected; unresolved inputs distinguished |
| [ ] | CP2-36 | P1 | Implement optional actor/event ddmin reduction | CP2-12, CP2-35 | Synthetic reducible fixtures; required actors remain; subset/complement candidates and outcomes logged |
| [ ] | CP2-37 | P1 | Implement horizon and bounded numeric reduction | CP2-03, CP2-35, CP2-36 | Target event plus post-event buffer retained; domain validity preserved; no unproved monotonicity assumptions |
| [ ] | CP2-38 | P1 | Implement reduction cache, budgets and final validation | CP2-28, CP2-32, CP2-37 | All calls charged; cached repetition evidence explicit; final 5/5 confirmation; zero reduction and flaky sources reported |
| [ ] | CP2-39 | P1 | Implement minimization bundle verification | CP2-18, CP2-38 | Original/candidate/final manifests and complexity vectors bound; minimality qualifications match actual tests |

Use a correctness fixture with known irrelevant context to verify the reducer, but keep it separate from discovered-case reduction statistics. Never add arbitrary context to a discovered source simply to improve its reduction percentage.

The analytic fixture verified the offline reducer, predicate, and bundle verifier. The labeled CARLA contact fixture verified live horizon reduction from 120 to 91 ticks with five successful final trials. Discovery-based evaluation remains pending an eligible E4 source. [Phase 13 engineering results](PHASE13.md)

## 8 Phase 14 experiments and analysis

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-40 | P1 | Run the frozen E3 discovery study | CP2-30 | 10 paired seeds, 100 proposals per method; every slot and error retained; family-level results |
| [ ] | CP2-41 | P1 | Run E4 critical-case and nominal-control confirmation | CP2-33, CP2-34, CP2-40 | Selected cases, five-repetition outcomes and quota shortfalls; no unassessed-case extrapolation |
| [ ] | CP2-42 | P1 | Run E5 on eligible stable cases | CP2-39, CP2-41 | Up to 10 cases, bounded costs, original/reduced comparisons and final retention results |
| [ ] | CP2-43 | P1 | Run E6 ablation and held-out oracle validation | CP2-30, CP2-40 | Two frozen variants, five seed pairs, 50 proposals; separate held-out fixtures and labeled sensitivity |
| [ ] | CP2-44 | P1 | Build paired statistical analysis | CP2-40, CP2-41, CP2-42, CP2-43 | Campaign-level estimates, paired uncertainty, censored discovery outcomes and explicit denominators |
| [ ] | CP2-45 | P1 | Produce all result plots from sealed data | CP2-44 | Figure scripts and plotted tables; counts derive from data; no selected-seed-only curves |

If the preferred budgets are infeasible, change and freeze the study size before inspecting main outcomes. An exploratory study can be reported honestly, but cannot be relabeled a full controlled study merely because it has attractive findings.

## 9 Phase 15 closure and reporting

| Done | ID | Priority | Task | Depends on | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-46 | P1 | Implement final campaign/case verification command | CP2-39, CP2-44 | Recompute oracle, features, coverage and summaries offline; detect changed or missing bound artifacts |
| [ ] | CP2-47 | P1 | Perform an independent acceptance run | CP2-45, CP2-46 | From documented setup, verify one nominal case, one available confirmed critical case and one available reduced case; disclose unavailable categories |
| [ ] | CP2-48 | P1 | Update README, paper, report and demonstration | CP2-44, CP2-45, CP2-47 | E2-E6 methods/results, all negative and null findings, image/evidence links and controller/map limitations |
| [ ] | CP2-49 | P1 | Freeze and package the CP2 checkpoint | CP2-46, CP2-47, CP2-48 | Versioned source, protocol, dependencies, dataset manifests, result tables, figures and verified archive checksum |

Do not claim CP2 is done based only on passing unit tests. Search, confirmation, reduction and final evidence verification each need recorded outcomes. Conversely, a scientifically valid null comparison does not imply unfinished software.

## 10 Optional extensions

| Done | ID | Priority | Extension | Start only after | Evidence and claim boundary |
| --- | --- | --- | --- | --- | --- |
| [ ] | CP2-50 | P2 | Add cut-in on a suitable multi-lane segment | CP2-30 | Separate surveyed geometry, domain and pilot; no assumption Town01 has an appropriate chosen segment |
| [ ] | CP2-51 | P2 | Add pedestrians or a second controller | CP2-40 | Own control/seed/geometry checks and separately reported comparisons |
| [ ] | CP2-52 | P2 | Test a second map, weather or changed execution seeds | CP2-41 | Distinct robustness study, not silently pooled into primary results |
| [ ] | CP2-53 | P2 | Compare minimization against a greedy baseline | CP2-42 | Same cases and call budgets; required before claiming comparative minimizer efficiency |
| [ ] | CP2-54 | P2 | Add visualization dashboard or parallel workers | CP2-49 | Dashboard derived from sealed data; workers use isolated servers and do not alter original budget semantics |

## 11 Suggested implementation sequence

1. Finish CP2-01 through CP2-06, then survey routes and prove nominal routed driving.
2. Build lead braking first, with multi-actor capture and offline oracle replay. Resolve evidence synchronization before expanding scenarios.
3. Add crossing traffic and optional context. Finish correctness fixtures and resource measurement.
4. Build coverage, corpus and the random generator, then add guided mutation and the campaign runner.
5. Complete the actual development pilot and freeze E3 before main runs.
6. Implement confirmation and minimization while keeping their budgets separate from discovery.
7. Run E3-E6, generate reports, perform independent acceptance and package the checkpoint.

The family and telemetry work will require iteration. The dependency table identifies final gates, not a claim that every module can be finished without revisiting earlier integration.

## 12 Required test coverage

Tests should challenge behavior and scientific accounting rather than duplicate implementation lines.

| Area | Essential cases |
| --- | --- |
| Scenario validity | Invalid units, unknown route, duplicate roles, missing required actors, overlap and unreachable triggers |
| Timing | One tick owner, deterministic trigger order, substep validation, reset/reseed, correct frame-0 convention |
| Evidence | Missing role/frame, last-tick contact, nonfinite geometry, partial writes, terminal event versus truncation |
| Oracle | Contact/non-contact, parked proximity, vertical separation, lawful wait, route completion and independent encounters |
| Coverage | Bin boundaries, inactive dimensions, feasible denominator, monotonicity and definition-version mismatch |
| Generators | Seeded decisions, unchanged domain, uniform baseline definition and deterministic corpus ties |
| Accounting | Invalid/duplicate slots, retries, timeout charges, interruption and exact resumption |
| Confirmation | Different actor IDs but same roles, changed collision partner, differing stop times and inadequate overlap |
| Minimization | Known irrelevant context, mandatory actor preservation, unrelated failure substitution, flaky predicates and budget exhaustion |
| Integrity | Changed trajectory, verdict, coverage delta, protocol, parent case, summary table or final archive |

Run the existing CP1 tests unchanged as regression coverage. Live integration fixtures and offline tests must have separate reports so a fake simulator cannot be mistaken for a new physical experiment.

## 13 Final acceptance checklist

- [ ] Existing CP1 regressions still pass; new live readiness evidence is available.
- [ ] Every published CP2 run identifies its source, controller, map, seed streams and environment.
- [ ] Both required families execute through the real adapter and route controller.
- [ ] Numerical evidence is complete and offline oracle replay agrees.
- [ ] Validity, criticality, distinctness, confirmation and minimization are separate fields.
- [ ] Coverage definitions and feasible denominators were frozen before E3.
- [ ] Random and guided campaigns have matched controls and auditable budgets.
- [ ] E2-E6 results, exclusions, failed trials and uncertainty are documented.
- [ ] First-critical-event plots retain campaigns with no discovery.
- [ ] Confirmed cases use fresh saved-case repetitions, with all outcomes retained.
- [ ] Minimized cases retain the target mechanism and disclose budget/minimality limits.
- [ ] Every main result figure can be regenerated from bound numerical artifacts.
- [ ] The report does not claim learned perception, universal safety or guaranteed search superiority.
- [ ] Independent acceptance can reproduce the documented available case types.
- [ ] The final source/protocol/data package verifies, and original CP1 data remains unchanged.

## 14 Deliverables for the review

Prepare a concise demonstration alongside the full evidence: explain the domains and controller; show one budgeted search comparison; inspect a critical case and its repeated outcomes; show a reduced case if one qualifies; and open the verification report. Include the final research report, phase results, plotted data, source/dependency versions, fixture labels, case index and replay instructions.

If no near-miss is discovered or no stable source can be reduced within the budget, the corresponding empirical claim must be marked unsupported. Publish the implemented capability, correctness fixtures and actual negative outcome instead of replacing the result with a staged scene.
