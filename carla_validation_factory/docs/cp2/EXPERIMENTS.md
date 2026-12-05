# CP2 experiment protocol

This is the proposed E2-E6 protocol for the [CP2 plan](README.md). No CP2 experiment has been executed by writing this document. Numerical budgets and thresholds are starting design choices to validate in the pilot, then freeze before collecting main-study results. The original paper names E2-E6 without prescribing these assignments.

## 1 Questions and claims

| Question | Experiment | Evidence required |
| --- | --- | --- |
| Can parameterized interactions be generated, executed and judged correctly? | E2 | Map-valid fixtures, trace completeness, independent oracle labels and pilot yield |
| Does guided search discover more diverse critical interactions than random search under the same attempt budget? | E3 | Paired seed-level coverage and discovery results with all proposals accounted for |
| Do discovered critical interactions reproduce? | E4 | Repeated saved-case executions with separate trace, event and outcome agreement |
| Can a confirmed case become simpler without changing the observed mechanism? | E5 | Original/reduced configurations, predicate evidence, reduction log and bounded cost |
| Are the conclusions sensitive to coverage choices, oracle thresholds and a coverage feedback ablation? | E6 | Frozen ablations, held-out oracle fixtures and clearly labeled sensitivity results |

The primary E3 endpoint is distinct provisional critical signatures per campaign at the fixed budget. Behavioral coverage and input coverage are secondary endpoints. E4 separately measures the stability of a predefined sample; unconfirmed E3 findings must not all be described as reproducible.

Novelty and criticality are not interchangeable. A novel scene can be nominal, and a repeated collision can be critical without increasing signature diversity. Signature diversity is an operational grouping, not a count of independently established root causes.

## 2 Freeze the protocol

Complete this record after E2 and before E3:

| Field | Freeze requirement |
| --- | --- |
| Simulator and runtime | CARLA/ScenarioRunner release identities, package locks and source fingerprints |
| Controller | BasicAgent wrapper, options, vehicle blueprint and speed-unit conversion |
| Map catalog | Surveyed routes, lane legality, conflict zones, map/OpenDRIVE digest |
| Scenario domains | Family-specific ranges, allowed categories, constraints and validation policy |
| Execution policy | Timestep, substeps, settling, horizon, event timing, termination and error policy |
| Oracle | Version, required evidence, all thresholds and precedence; fixture set identities |
| Coverage | Fixed feature definitions, bin edges, feasible denominator and weights |
| Search | Parent weighting, mutation distribution, exploration probability and common initial cases |
| Seeds | Pilot list, main list, confirmation policy and analysis RNG seed |
| Budgets | Proposal slots, valid execution caps if any, wall-clock cutoff and retry allowance |
| Recording | Identical artifact and sensor policy for both methods |
| Statistics | Primary endpoint, paired estimator, uncertainty method and sensitivity analyses |
| Exclusions | Infrastructure failures, invalid geometry, unavailable evidence and reporting treatment |

Persist this as a versioned campaign specification and hash it into every run. If a correctness bug requires a change after freezing, create a new protocol version and rerun the affected comparison. Do not pool incompatible versions or retain only the runs that favor a method.

## 3 Accounting and fair comparison

### The primary budget unit

A proposal slot is one canonical scenario candidate returned by a strategy to the campaign runner. Every slot is logged, including invalid and duplicate candidates. A valid, nonduplicate proposal can invoke CARLA once. Infrastructure retries use a separate capped pool and retain links to the original slot and consumed time. No method receives free resampling until it obtains a valid run.

Use the same fixed family schedule, final domains, initial cases, controller, world reset, oracle, evidence policy and maximum horizon. Counterbalance execution order across seed pairs to reduce time-of-day and server-aging effects. Run one simulator process serially for the initial study; two simultaneous ticking clients would invalidate that design.

The first 10 proposals in each paired campaign are common initialization cases and count within each method's budget. Their executions are not shared: each method runs them under the same execution-seed schedule. After initialization, strategies retain independent corpora and RNG state. Do not transfer a guided discovery into the random baseline's initial corpus.

Derive named generation and execution seed streams deterministically from the master seed, family and attempt; store the derivation algorithm. The same paired campaign seed controls comparable experimental conditions, but does not imply the two adaptive methods receive identical scenario inputs after initialization.

Report both attempt-normalized outcomes and valid-run-normalized descriptive outcomes. Report actual simulator calls, ticks, wall time and invalid yield. If guided search is much slower, an equal-attempt result is not proof of equal-wall-time superiority; label that limitation or run a separately budgeted time-limited study.

### Status handling

`INVALID_SPEC`, `DUPLICATE`, spawn failure, sensor failure and server timeout remain visible. Only complete, valid numerical evidence can contribute observed coverage or provisional critical signatures. A valid collision is not excluded because ScenarioRunner's criteria fail. A crashed simulator is not a collision discovery. A duplicate signature is not another distinct signature, although its occurrence still counts in the critical-run rate.

Record actual completion reason for every run. Legitimate terminal events use the versioned schema-v2 contract. Never bypass CP1's short-trace guard merely to make a CP2 run count as complete.

## 4 Budget and resource plan

### Proposed campaign sizes

| Stage | Design | Maximum primary slots or calls |
| --- | --- | --- |
| Live CP1 readiness | Nominal reference plus three replicas | 4 execution calls; replay tracked separately |
| E2 fixture validation | 12 labeled live fixtures x 3 repetitions | 36 calls |
| E2 development pilot | 5 paired seeds x 2 methods x 30 proposals | 300 proposal slots |
| E3 main discovery | 10 paired seeds x 2 methods x 100 proposals | 2,000 proposal slots |
| E4 critical-case confirmation | Up to 20 cases per method x 5 fresh repetitions | Up to 200 calls |
| E4 nominal controls | 2 cases per family per method x 3 repetitions | Up to 24 calls |
| E5 minimization | Up to 10 eligible cases x 100 simulator calls | Up to 1,000 calls |
| E6 coverage ablation | 5 paired seeds x 2 variants x 50 proposals | 500 proposal slots |
| E6 held-out oracle check | 12 held-out fixtures x 3 repetitions | 36 calls |

Across these stages, the maximum before infrastructure retries is 4,100 calls if every proposal is executable and all confirmation/minimization quotas are filled. These are not 4,100 independent statistical samples. Proposed slots total 2,800; rejection and duplication can reduce actual execution calls. Minimized-case final repetitions are included in each case's 100-call cap, not added invisibly afterward.

After pilot timing, reserve an explicit infrastructure retry pool of at most 10% of the planned executed-call allocation for each experiment, rounded down, plus a declared wall-clock ceiling. Unused retry capacity does not become extra discovery budget. A source of repeated server failures should be repaired before the main study, rather than consuming unbounded retries.

### Minimum and preferred study sizes

The preferred E3 plan uses 10 seed pairs and 100 attempts per method per seed. If hardware or time prevents that, a smaller 5-pair, 30-attempt study is exploratory and must be labeled as such. Decide before main-result inspection. A small study can demonstrate implementation and produce case studies but offers weaker comparative evidence; the pilot does not automatically become the main experiment because its results look favorable.

Measure median and tail reset/execution times, bytes per run, recording growth and campaign recovery cost. Do not start a 2,000-proposal study before confirming disk capacity and the configured maximum runtime. Track all numerical evidence and generated deliverables; choose compressed artifacts or a documented large-artifact destination when necessary, preserving manifests and links. Do not silently ignore result folders or delete unsuccessful cases.

## 5 E2 parameterization and oracle validation

### Purpose

Validate that the test harness can create the intended interaction, that its controller follows a route, and that recorded evidence can be judged independently. E2 establishes correctness and practical domains, not guided-search superiority.

### Procedure

1. Build six live fixtures per core family covering nominal separation, interaction close to a threshold, expected contact, route completion, a deliberate progress obstruction and an invalid/unrealizable setup as appropriate. Invalid fixtures are expected to be rejected, not forced into simulation.
2. Complete the additional synthetic geometry checks for parked proximity, vertical separation, rotated footprints and missing data. They need not all be realizable as live Town01 scenes.
3. Label expected physical events using scenario geometry and independent trace/video review. Keep ScenarioRunner's built-in verdict as a secondary comparison, not ground truth by definition.
4. Execute each valid live fixture three times; include invalid fixture attempts in the ledger without inventing successful traces. The 36-call budget is an upper bound.
5. Verify all saved oracle inputs, actor roles, final-frame evidence and deterministic trigger order. Rejudge the saved inputs offline and compare exact reports.
6. Run the 300-proposal development pilot to measure valid-run yield, infrastructure error rate, runtime, coverage occupancy and whether the domain contains varied interactions.
7. Refine domains, fixtures and bins using development data only. Record each change. Freeze the primary protocol and choose disjoint main campaign seeds.

### Acceptance and outputs

Nominal route fixtures complete without nuisance guardrail contact. Deliberately invalid scenes cannot become nominal PASS. Labeled collision and non-contact encounters are distinguishable. Required actor traces have no unexplained gaps, and offline rejudgment matches live-captured evidence. Sensor uncertainty remains explicit.

Produce a domain/route catalog, fixture table, event-label comparison, pilot validity report, runtime/storage estimates and the frozen E3 protocol. If the domain cannot produce meaningful interactions, fix it before comparing search algorithms. Do not guarantee a particular failure rate by constructing the main domain around observed winning cases.

## 6 E3 random versus coverage-guided discovery

### Design

Run 10 independent paired campaign seeds. Each method gets 100 proposal slots per seed, with 50 slots for each family. Use the random and coverage-guided strategies defined in [Architecture](ARCHITECTURE.md#10-random-and-coverage-guided-search). Keep controller, map, oracle, coverage bins and runtime controls identical. Reset world and required RNGs between executed cases.

### Metrics

| Metric | Definition |
| --- | --- |
| Distinct provisional critical signatures | Count of frozen signature groups observed in valid runs; primary endpoint at attempt 100 |
| Critical-run rate | Valid critical executions divided by valid judged executions; report denominator and per-campaign values |
| Discovery yield per attempt | Valid critical executions divided by all proposal slots |
| Input coverage | Visited feasible input-bin pairs divided by the frozen declared feasible count |
| Behavioral coverage | Visited interaction-feature cells under the frozen behavioral definition |
| First-critical attempt | Earliest proposal ordinal with a valid critical event; missing when none is found |
| Valid execution yield | Valid completed judged runs divided by all proposal slots |
| Duplicate rate | Exact within-campaign duplicate cases divided by proposals |
| Infrastructure error rate | Failed execution calls divided by executed calls, with status breakdown |
| Cost | Actual calls, simulated ticks, runtime components and retained bytes |

Freeze signatures before E3, for example `(family, event_category, role_pair_type, conflict_region, relative_heading_bin, approach_speed_bin)`. Report the exact definition and a coarser grouping as a sensitivity analysis. Do not insert continuous coordinates or raw actor IDs, which would make almost every collision appear unique. Coarse signatures also do not prove independent root causes.

### Required figures and tables

- Input coverage and behavioral coverage versus proposal ordinal, with per-seed traces or intervals.
- Distinct critical signatures versus proposal ordinal.
- Per-seed endpoint comparison for both methods, with paired differences.
- Fraction of campaigns discovering a first critical event by each budget point.
- Yield and status breakdown, including invalid proposals and failures.
- Table of all candidate critical cases, their signatures and evidence links.

Campaigns with no critical event are right-censored at the budget. Do not average only successful discovery times or replace a missing first event with a fabricated ordinary observation at attempt 100. Display the number of censored campaigns explicitly.

## 7 E4 reproducibility of discoveries

### Case selection

Select up to 20 distinct critical cases from each method using a frozen seeded sampling rule stratified by family and signature. Where enough cases exist, target 10 per family. Use all available eligible cases when a stratum has fewer, report the shortfall and keep it visible. Do not choose only the cases already known to repeat. Select nominal controls by the same predefined method, up to two per family and method.

Each case is a saved scenario, resolved geometry, execution seed and controller/environment policy. Re-execute that case; do not ask the generator to rediscover it. Use five fresh critical-case repetitions, with the source discovery run excluded from the confirmation numerator.

### Measures

For each repetition report strict required-actor trace agreement, event-role/mechanism agreement, event-time difference and oracle category agreement. Keep the initial CP1 tolerances through the pilot unless the protocol records a justified change before E3. Never declare overall agreement from the ego position alone.

An empirical confirmed critical case has the same target mechanism in at least 4/5 fresh repetitions. A minimization-eligible stable case needs 5/5. These are operational gates, not proof of a true success probability of 80% or 100%. Store every repetition, including failed confirmation and infrastructure outcomes.

If an infrastructure failure uses a retry, include the retry ledger. If the allowed evidence cannot be collected within the retry policy, classify confirmation as unresolved rather than treating the missing repetition as a nominal or successful physical outcome. Report all categories and denominators.

### Outputs

Produce case-level agreement tables, error distributions, outcome-consistency intervals and a gallery of confirmed cases. Report the confirmed distinct signatures only for the assessed sample. Do not extrapolate that every E3 provisional signature has been confirmed. A new execution seed is a separate robustness test, not an exact re-execution of the same case.

## 8 E5 counterexample minimization

### Selection and budget

Choose up to 10 E4 cases with 5/5 mechanism retention, balanced across methods and families where available. Use a predefined ordering, not the visually most impressive reduction. Do not add irrelevant actors to a discovered case merely to create an easy reduction. Dedicated removable-context fixtures are useful correctness tests, but are labeled fixtures and excluded from the empirical reduction cohort.

Each case receives at most 100 actual simulator calls, including rejected reduction tests, intermediate confirmation and final confirmation. Keep a separate clock limit. Reserve the last five calls for final validation of the retained best case. If a proposal cannot obtain the required repetitions within the remaining budget, do not claim it is confirmed.

### Method

Remove optional actors and events with ddmin-style tests, shorten the horizon while retaining the event, then simplify numeric parameters with bounded coordinate search. Freeze the target signature and required scenario preconditions. Unresolved predicate results cannot justify deletion or minimality.

An accepted intermediate candidate needs 3/3 fresh repetitions preserving the mechanism; final acceptance needs 5/5 fresh repetitions. The source case's E4 results remain separately identified. If no simplification passes, retain the source and report zero reduction. If a source becomes flaky, report minimization as unresolved rather than switching to a different failure category.

### Metrics and claims

Report optional actor count, optional event count, horizon ticks, normalized parameter distance from nominal, predicate calls, unresolved tests, cache reuse, runtime and final mechanism retention. Compute actor reduction only when the source has removable optional actors; otherwise report not applicable rather than divide by zero.

Claim structural 1-minimality only if every allowed single remaining structural removal has been tested under the stated predicate and none preserves failure. Numeric local reduction is not global minimality. A call-limited result is budget-limited. Do not claim that ddmin is faster than another minimizer without a separately budgeted comparison to that minimizer. The reduction principle comes from [Zeller and Hildebrandt](https://www.st.cs.uni-saarland.de/dd/); this experiment evaluates the project-specific predicate and operations.

Required outputs are original/reduced case pairs, a step-by-step reduction trace, complexity plots, a cost table and final confirmation evidence. Show the same case and camera policy before and after; video is supplemental to the evidence.

## 9 E6 ablation and sensitivity

### Coverage feedback ablation

Compare full guided search against an input-coverage-only corpus variant using five new paired seeds and 50 proposals per variant. Both keep the same mutation policy, 20% uniform exploration and initial cases. The ablation removes behavioral feedback from both corpus retention and parent weighting; it does not change controller, domain or oracle. These 500 proposal slots are additional to E3 and are not silently pooled into it.

Analyze whether behavioral feedback changes behavioral coverage and provisional signature diversity. A difference is evidence about this implementation under this domain, not a general theorem about guided search. If the dataset is too small for a clear comparison, report uncertainty.

### Oracle check on held-out fixtures

Reserve 12 separately specified live fixtures not used to tune E2's thresholds, and execute each valid fixture three times. Include nominal and critical encounters close to chosen thresholds where realizable. Use independent trace/video labels, report disagreements and publish precision/recall only with explicit labels and denominators. No small fixture set establishes exhaustive oracle correctness.

### Offline sensitivity

Rejudge saved traces with a predeclared near-miss surface-gap sweep, initially 0.5, 1.0 and 1.5 m. Recompute descriptive coverage under one coarser bin definition, and assess coarser signature grouping. Keep the primary frozen definition as the main result. Rebinning a saved trajectory does not show how an adaptive search would have behaved if it had used those bins; that requires another actual campaign.

If resources permit, add a second map or changed execution seeds as a separately labeled extension. Neither is required for the minimal core, and neither should be presented as completed if only Town01 was tested.

## 10 Statistical analysis

The independent analysis unit for E3 is the campaign seed pair, not a simulation tick, collision callback or individual adaptive proposal. Summarize each campaign's endpoint, calculate guided-minus-random differences within seed pairs, and report every paired observation as well as aggregate effects.

Use a predefined paired bootstrap across the 10 seed pairs, with a recorded analysis seed, 10,000 resamples and a stated 95% interval method. BCa is a reasonable default; if the result is degenerate or the method cannot form an interval, report that failure and the observed paired distribution rather than inventing precision. With 10 pairs, uncertainty can be large and the study is not guaranteed to detect a meaningful effect. Pilot variability should guide a sample-size decision before E3, not after observing the preferred winner.

If using SciPy, select a release compatible with the analysis environment and lock it separately; the latest SciPy must not be added blindly to the Python 3.10/NumPy 1.24.4 simulator environment. The [SciPy bootstrap documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html) describes paired resampling and available interval methods.

Present medians, interquartile ranges and means where appropriate, paired effect sizes, denominator counts and uncertainty. Classify endpoints other than the frozen primary endpoint as secondary or exploratory. Do not select a significance test after viewing results or treat a small p-value as a safety guarantee. For E4, present case-level proportions and clearly label any interval's sampling assumptions; repeated same-seed physics executions may be correlated.

For curves, do not pool masks across seeds into one cumulative coverage count. Summarize campaign-level coverage at matched attempt indices. A monotone envelope chosen from the best seed is not representative performance.

## 11 Reproducible artifacts

Every figure must have a script, an input manifest or ledger hash, a plotted-data table, a protocol version and axis/units/denominator labels. Scripts derive counts and labels from data; no hardcoded 18/20-style annotations.

Proposed final artifacts:

| Artifact | Required contents |
| --- | --- |
| `cp2_protocol.json` | Frozen domains, controller, coverage, oracle, seeds and budgets |
| `attempts.jsonl` | Every proposal, validation outcome, execution status and retry |
| `campaign_summary.csv` | One row per method and campaign seed |
| `critical_cases.csv` | Cases, signatures, validity and confirmation status |
| `confirmation_summary.csv` | Per-case and per-repetition trace/event/outcome results |
| `minimization_summary.csv` | Complexity, cost, stability and minimality qualifications |
| `cp2_report.json` | Aggregate results and manifest bindings |
| Figure data and scripts | Coverage, discoveries, yield, reproducibility and reduction plots |
| Case bundles | Scenario, actor traces, oracle evidence, recording policy and verified manifests |
| Final report | Findings, unsuccessful runs, assumptions, threats to validity and limited claims |

Keep CP1 data and its original report IDs unchanged. Numerical results, failed trials and unresolved cases are part of the experiment, not disposable intermediate files.

## 12 Reporting rules

Report measured results without assuming guided search wins. Distinguish executed, valid, critical, provisionally distinct, confirmed and minimized cases. A run can satisfy one label without satisfying the next. Keep nominal cases and infrastructure failures visible.

Do not describe ground-truth BasicAgent tests as learned perception evaluation, whole-system safety certification, universal CARLA determinism or formal proof of an autonomous-driving defect. State the tested map, controller, release, hardware, scenario families, budget and oracle definition with each main conclusion.
