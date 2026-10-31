# Architecture deep dive: Simulation and evidence

Status (2026-10-31): open. Read-only architectural review at commit `b3bb8d85`.
5 critical, 8 high, and 1 medium gaps.

Part of [the architecture audit](architecture-audit.md); the consolidated index
is [the gap register](architecture-gaps.md). This file holds the evidence,
options, and recommendation per gap.
# Simulation, scene, and evidence architecture: gap analysis

Domain: fidelity, sim-to-real, scenario coverage, determinism, capacity, the
scene/job contract, evidence, statistics, backend abstraction, the human
baseline, and the boundary of what simulation can prove. Read-only review of
`docs/simulation/`, `docs/simulation/scene/`, `docs/evaluation/`,
`docs/general-architecture/verification.md`, `docs/development-context.md`, and
`docs/prd.md`. Findings are architectural; no prose or one-line code defects are
reported.

### SIMA-1 · There is no fidelity requirements document or claim-to-phenomenon map

Severity: critical

**What the architecture must decide:** which physical phenomena each product
claim depends on (contact, friction, wheel slip, structural compliance, water
mass and flow, wind and hose loads, terrain relief and soft ground, sensor noise,
actuation latency, and failures), what fidelity each needs, and what evidence
shows the representation is adequate for that claim.

**What exists today:** representations are chosen piecemeal and justified
locally: a height field, boxes and convex meshes
(simulation ADR 07 (`docs/simulation/ADR.md`)), a passive reduced beam for the
mast (hardware-definition ADR 03 (`docs/simulation/hardware-definition/ADR.md`)),
a tufted compliant brush (`ROB-006`), and a serial MuJoCo backend
(simulation ADR 03 (`docs/simulation/ADR.md`)). Out-of-scope lists exist in
hardware-definition requirements (`docs/simulation/hardware-definition/requirements.md`)
and the terrain feature (`docs/simulation/scene/features/terrain/requirements.md`),
and development context (`docs/development-context.md`) states that physical
dynamics are simulator parameters, not calibrated.

**What is missing:** an owned fidelity specification, a mapping from each
requirement and each reported metric to the phenomena it assumes, a fidelity
level per phenomenon, and a validation that the representation changes the
decision the way the physical phenomenon would. The existing checks prove a
representation exists and is stable; they do not prove it is adequate. There is
also no gap analysis against the real machine: no list of omitted phenomena with
their expected effect on job completion or safety.

**Consequence:** the qualification rate is a number over an unspecified physical
world. A policy can pass because the contact, slip, or compliance model is
convenient, and no review can say which product claim the result supports. This
is the root gap behind most of the findings below.

**Where it should live:** a new canonical `docs/simulation/fidelity.md`, owned by
the simulation epic and routed from `docs/README.md`; each feature's
`requirements.md` cites the fidelity rows it depends on.

**Recommendation:** publish a claim-to-phenomenon matrix with a fidelity level
and a validation method per row; make a claim fail review when a phenomenon it
depends on has no representation or no validation; record the fidelity revision
in the scene manifest and the qualification report.

### SIMA-2 · No parameter-identification plan and no sensitivity analysis of the rate

Severity: high

**What the architecture must decide:** which parameters must be identified
before a simulated result can be interpreted (mass and centre of mass, friction
and slip, tyre and contact stiffness, brush normal force, mast stiffness and
damping, actuator limits and lag, terrain roughness), how each is measured, in
what order, and how the remaining uncertainty propagates into the reported rate.

**What exists today:** the parameters are explicitly guesses:
development context (`docs/development-context.md`) lists mass, wind, water,
cleaning force, and physical dynamics as assumed; `skid_steer_yaw_gain` is
recorded as “not calibrated slip”
(hardware data models (`docs/simulation/hardware-definition/data-models.md`)); the
only quantitative mechanics check is the mast deflection against a closed-form
beam (0.1127 m).

**What is missing:** a parameter register with provenance and uncertainty per
value, an identification experiment plan, calibration experiments for the
quantities that can be measured before hardware exists, and a sensitivity
analysis that reruns a qualification subset under plausible parameter extremes
and publishes the resulting rate band. There is also no rule for which parameters
a counted attempt may hold fixed and which must be varied.

**Consequence:** nobody can say whether 90% survives a 20% change in friction,
mast mass, or brush force. The P2 field trial can invalidate the result with no
diagnostic path back to the parameter that caused it, and a repair cannot be
prioritised.

**Where it should live:** `docs/simulation/fidelity.md` for the rule; a
`docs/simulation/experiments/` record for each identification or sensitivity
experiment; a parameter register owned with `docs/hardware/architecture.md`.

**Recommendation:** require a parameter register with a measured, quoted, or
assumed label and an uncertainty; run a pre-registered sensitivity sweep on a
fixed subset before the first qualification run; report the rate under nominal
and extreme parameter sets, and treat a rate that inverts under plausible
parameters as not established.

### SIMA-3 · No sensor, actuation, or domain-randomisation policy

Severity: high

**What the architecture must decide:** what the policy is allowed to observe in
simulation (camera noise, exposure, motion blur, depth noise, calibration error,
dropouts, stale channels), what actuation imperfections exist (command lag,
deadband, wheel slip, mast backlash), and whether training and qualification run
on nominal or randomised conditions. If randomised, the seed and the parameter
distribution must be part of the frozen candidate.

**What exists today:** the policy observation deliberately carries exact measured
chassis and joint values and explicit channel states, and the simulator supplies
those values directly; camera calibration is exact. `ChannelState` models missing
and stale channels, but nothing in the contract makes a channel noisy, delayed,
or miscalibrated. The benchmark
notes that its physics runs contain no wind and no robot self-collision, and the
rendered images are exact geometry renders.

**What is missing:** a declared observation and actuation model in the backend
contract, a versioned imperfection/randomisation catalogue, a split between a
nominal qualification mode and a robustness mode, and a rule that a model-backed
policy evaluated only on exact observations cannot support a robustness claim.
The same catalogue must cover injected faults — sensor failure, actuator fault,
connectivity loss — with the same seeding and freeze rule. The data-adequacy
audit mentions coverage of “failure conditions” but defines no sensor or
actuation failure distribution.

**Consequence:** a policy can learn to exploit perfect state, perfect calibration,
and zero latency; the reported rate measures the simulator’s cleanliness, not the
machine’s. The gap is invisible because every observation is formally “measured”.

**Where it should live:** `docs/simulation/fidelity.md` for the model; the sensor
rig contract and `docs/policy/data.md` for the split and randomisation policy.

**Recommendation:** add a versioned observation model (noise, latency, dropout,
calibration error) and an actuation model (lag, deadband, slip) to the backend
contract; make the qualification mode explicit and freeze its seed; publish a
nominal rate and a perturbed-rate band, and refuse a robustness claim without the
latter.

### SIMA-4 · Wind, hose drag, and external loads are safety inputs, not simulated physics

Severity: critical

**What the architecture must decide:** whether environmental and hose loads are
applied to the simulated machine or only consumed by the stability calculator,
where the load is applied, what the time profile is, and how the measured
response (deflection, support unloading, tipping) is compared with the analytic
safety model.

**What exists today:** `WindProfile` is sampled and passed to the stability
evaluator, which computes an overturning moment from a horizontal force at the
estimated mast centre of mass
(stability requirements (`docs/runtime/features/stability/requirements.md`)).
Hardware stability (`docs/hardware/stability.md`) requires distributed mast loads,
concentrated head loads, hose drag, gust profiles, and realistic sensor and
actuator latency for the wind cases. The MuJoCo benchmark explicitly excludes
wind, and the backend contract has no external-load input.

**What is missing:** a disturbance channel in the backend contract, a scenario
disturbance record in the scene or job specification, hose drag and snag as
physical loads, and a paired test showing that the safety refusal threshold
matches the pose at which the simulated machine actually loses margin. Wind is
also absent from the job-condition quotas, so no counted attempt is required to
run under a declared wind condition.

**Consequence:** “passes the lateral wind and gust simulation checks” proves a
calculator, not the machine. A retraction can be certified while the mast is
never pushed, and the support-load sensor never sees the disturbance that the
real machine would.

**Where it should live:** the simulator contract in
`docs/simulation/architecture.md`, the backend document, and
`docs/hardware/stability.md`; wind and hose conditions belong in the scene/job
specification and the quota set.

**Recommendation:** add a versioned external-load channel to `EnvironmentAdapter`
and the scene specification; require each wind case to assert a measured response
as well as a refusal; add wind and hose-drag conditions to the mandatory
qualification strata or declare them outside the measured domain.

### SIMA-5 · Water, battery, and time budgets have no simulated source

Severity: high

**What the architecture must decide:** which resource state is simulated
(water level and flow, battery energy, job time), which is estimated, and which
one the success test may use. A budget that decides success must be measured, not
planned.

**What exists today:** a successful attempt must stay “inside the preregistered
simulation-time, water, and battery budget”
(evaluation architecture (`docs/evaluation/architecture.md`)). The job model
carries `estimated_water_l` and `estimated_battery_wh` per pane, and stability
consumes `tank_fill_fraction`; the water actuator is on/off. The cleaning feature
explicitly defers fluid behaviour, and the paper states water is not simulated.

**What is missing:** a tank state that depletes, a measured flow, a battery state
that drains, a measured job-time budget, and a rule for how exhaustion becomes a
job outcome. There is no producer for the “water exhaustion” and battery inputs
that `ENV-007` requires the report to publish.

**Consequence:** an attempt can stay inside a water or battery budget by
construction because the budget is a planning estimate. Water exhaustion is
unobservable, tank mass never changes during a job, and a job can complete with
no water delivery. The reported water and battery figures are not evidence.

**Where it should live:** the simulation session measurement contract and the
job-completion test in `docs/evaluation/features/policy-qualification/`; the
resource model belongs in the simulation epic.

**Recommendation:** add a typed resource state to the session observation and the
job record, make depletion and exhaustion events measurable, and refuse a job
specification whose success budget has no measured producer. Keep estimates as
planning fields, never as the success test.

### SIMA-6 · The job specification and expected outcomes are self-declared, and the challenge set has no producer

Severity: critical

**What the architecture must decide:** who authors a job, how each expected
outcome (reachable, manual, skip, impossible, counted) is derived from geometry,
robot kinematics, stability, clearance, water, and the job-site edge, how that
derivation is independently checked, and what makes a manifest physically
impossible rather than merely inconvenient.

**What exists today:** `ResidentialTaskTruth` carries target panes, eligible and
required counts, an expected manual count, water mode, and scheduled dynamic
changes. In the generator, the required count equals the eligible count, the
manual count is the number of panes whose `reachable` flag is false, and the
dynamic change is a seed-modulo schedule with a fixed `REPLAN` response. The
`reachable` flag is written by the generator, not derived by a reach or stability
analysis. The challenge set is “physically impossible or fault-only manifests”
with a declared reason, and the reservation rule for it is an open question
(policy-qualification ADR (`docs/evaluation/features/policy-qualification/ADR.md`)).
Quota predicates are also an open question: “how is a quota predicate derived
from compiled geometry, and where is that derivation recorded?”

**What is missing:** an owned job-specification data model and derivation
procedure, an independent reachability/feasibility check at generation time, a
stored derivation digest per expected outcome, a validator for an impossible
manifest, and a challenge-set authoring rule. “Completion-eligible” is currently
a generator assertion.

**Consequence:** the denominator of the headline rate is a tag. An unreachable
pane can be counted as required, an easy job can be labelled hard, and a hard
manifest can be moved to the challenge set by assertion. The policy-specification
independence rule protects against policy authorship but not against generator
authorship of the answer.

**Where it should live:** a new job-specification feature with its own
`requirements.md`, `data-models.md`, and validation, under evaluation or scene;
`ENV-001`/`ENV-004` and the challenge-set ADR point to it.

**Recommendation:** derive each expected outcome with a separate
geometry-plus-kinematics-plus-stability analysis, store the analysis revision and
digest beside the outcome, require a second independent check for eligibility and
impossibility, and make a quota predicate a checked function of compiled geometry
rather than a tag.

### SIMA-7 · Coverage is quota counts, not a measured condition space

Severity: high

**What the architecture must decide:** the dimensions of the operating-domain
condition space (settlement and housing form, front/side/rear access, ground and
terrain, grade, height, water supply, weather, wetness, lighting, occupancy,
dirt, faults, connectivity), the coverage metric over that space, the sampling
strategy across splits, and what an unseen condition means for the claim.

**What exists today:** `ENV-005` lists the scene conditions, `ENV-011` sets
mandatory quotas, `ENV-012` requires 1,000 structurally distinct scenes, and the
scene README reports categorical, pair, bin, terrain, and soiling condition
closures. The quota set covers property form, access side, height, ground
material, grade bands, raised/terraced access, narrow access, water supply, and a
solvable site change. Material distinctness is defined by a structural signature
that deliberately excludes seed and identifier changes.

**What is missing:** a versioned condition-space catalogue with cells and
predicates, a coverage metric beyond “each quota has 20 attempts” (pairwise or
t-wise coverage, per-cell counts, and a declared shortfall), environmental and
fault conditions in the space, and a rule for conditions the generator cannot
produce. There is also no rule for a condition discovered after the suite is
frozen by a field trial, a new seed, or an error cluster: whether it invalidates
the rate, narrows the claim, or is simply a new unsupported case. Weather is the
clearest omission: the operating domain says wind matters
and the field trial requires wind cases, but no qualification quota exercises it.
Persons, wet ground, low sun, sensor dropouts, and connectivity loss are in the
same position.

**Consequence:** 1,000 distinct scenes can still leave large parts of the
operating domain untested, and 90% can be earned on a benign slice. “Distinct” is
not “covering”, and the report has no way to say which conditions the rate
excludes.

**Where it should live:** a `docs/simulation/scene/coverage.md` (or the scene
architecture) plus `ENV-011`; the coverage metric is a property of the scene set,
not a policy-qualification artefact.

**Recommendation:** define the condition space as a versioned catalogue with
predicate-derived cells; compute and publish pairwise/t-wise coverage and
per-cell counts; add the environmental and fault dimensions the claim depends on;
declare the cells the generator cannot produce as outside the measured domain
rather than silently absent.

### SIMA-8 · The statistical design of the qualification suite is unresolved and internally inconsistent

Severity: critical

**What the architecture must decide:** the estimator for the rate and interval,
the exact pass rule, the sample size and power, the treatment of multiplicity
across quotas and tiers, the safety-event bound, and the pre-registered analysis
plan for a one-shot run.

**What exists today:** at least 100 completion-eligible jobs, at least 20 per
mandatory quota, a 90% bar overall and per quota, and a 95% interval in the
report. The CI method, the report table, the “too few attempts” case, the
challenge-set reservation, and the quota predicate are all open questions in the
policy-qualification ADR (`docs/evaluation/features/policy-qualification/ADR.md`).
Requirements say the observed rate must reach 90%, which implies a point-estimate
rule, while also publishing an interval. The data-adequacy audit names
`STATISTICAL_POWER_INADEQUATE` but defines no power rule.

**What is missing:** the estimator (Clopper–Pearson, Wilson, or other), whether
the bar is the point estimate or a confidence bound, a power/precision analysis,
a multiplicity rule for roughly a dozen quotas plus the overall rate and the
zero-critical-safety bar, and a rule for a quota with too few attempts. With
n=20 per quota, 18/20 is 90% and 17/20 is 85%; a true 95% policy has about a 7.5%
chance of at least three failures in 20, so each quota carries a ~7.5%
false-failure rate before any multiplicity correction. If the quotas were
independent, twelve of them would give roughly a 60% chance of failing at least
one; overlapping quotas reduce the joint figure but not the per-quota error. A
20/20 quota still has a Clopper–Pearson 95% lower bound near 83%,
so a “90% lower bound” rule is unreachable at the stated sample size. The
interval, as specified, cannot be doing the work the prose implies.

**Consequence:** the pass/fail outcome is dominated by sampling noise and by
whichever estimator is chosen after the fact. The one-run rule then makes a
borderline draw final, and a true 90–95% policy has a substantial chance of
missing the bar for statistical reasons rather than capability.

**Where it should live:** a pre-registered statistical analysis plan owned by
policy qualification, referenced from its requirements and report data model;
the ADR resolves the estimator and the pass rule.

**Recommendation:** pre-register the estimator, the pass rule, and the
multiplicity correction before any run; derive sample sizes from a stated
minimum detectable difference and power target; report the safety bar as a
one-sided upper bound with its n; define the under-filled-quota outcome; and
state explicitly whether a failure at the bar is a capability failure or an
inconclusive draw.

### SIMA-9 · “Same result” is undefined across machines, threads, and backends

Severity: high

**What the architecture must decide:** the determinism levels the project
guarantees (report reconstruction from stored traces, same-machine step
equivalence, cross-machine tolerance equivalence), the tolerance per measured
quantity, the pinned solver and floating-point configuration, and how a
model-backed policy’s nondeterminism is handled.

**What exists today:** fixed seeds, simulation time as the only clock, a
hash-chained episode trace, and a requirement that two runs of one scene, seed,
revision set, and command sequence produce “the same step-scoped values within
the recorded tolerances”
(timing (`docs/simulation/simulation-loop/timing.md`)). The benchmark reports
identical final-pose hashes for repeated runs and four parallel processes on one
laptop with one thread per process. The revision bundle records a simulator
backend revision and a loader revision.

**What is missing:** the tolerance values and where they are registered, the
solver settings that must be pinned (integrator, friction cone, iterations,
warm-start, threads), the treatment of CPU/compiler floating-point differences,
the renderer’s GPU nondeterminism (explicitly allowed to vary without changing
behaviour), and a cross-machine reproducibility test. The model-backed policy is
also nondeterministic: the frozen candidate records a checkpoint, prompt, and
threshold but not the sampling configuration, provider revision, or replay
policy, and the report is “rebuilt” from stored records rather than re-executed.

**Consequence:** a published rate is reconstructable on the machine that
produced it but may not be reproducible elsewhere, and a small tolerance change
can flip a near-threshold outcome. The claim “an independent reader can rebuild
the report” is true for arithmetic over stored records and false for the
simulation that produced them, and the documents do not separate the two.

**Where it should live:** a determinism ADR under `docs/simulation/`, with the
tolerance registry in the backend or scene data models; `timing.md` carries the
levels.

**Recommendation:** define L0/L1/L2 determinism explicitly; pin and record the
solver, thread, and floating-point configuration in the revision bundle; publish
a tolerance registry per measured value; add a cross-machine rerun check on a
fixed scenario set; and state that a model-backed run is reconstructed, not
reproduced, unless outputs are replayed from storage.

### SIMA-10 · No end-to-end capacity, cost, or interrupted-run protocol

Severity: high

**What the architecture must decide:** the wall-clock, storage, and money budget
for one qualification run; how 100 jobs and 1,000-scene corpora are sharded and
merged; what happens when a host, provider, or process fails mid-run; and whether
an interrupted run consumes the suite.

**What exists today:** per-scene physics measurements from the MuJoCo benchmark
(4.4–7.4 ms build, 4.5–15× real time with contact, 129 MB, four concurrent
processes on a laptop) and a policy-pacing estimate of roughly 1.4–2.5× real time
because the loop waits for the next inference chunk. The scene README reports a
peak of 8.79 GB and sizes the runner at 10 GiB. Compute is “a person’s judgement”
with no dispatch or transport
(compute (`docs/infrastructure/compute.md`)). A missing result is a failure; a
failed run is kept; the next candidate needs a fresh suite.

**What is missing:** an end-to-end run budget derived from simulated job length,
inference calls, rendering, and storage; a parallel/sharding design with
per-attempt atomicity and a merge that preserves the counted set; storage growth
for 100 Hz traces, observations, and renders; a cost-per-run figure (tokens,
provider, machine); and a run state machine for abort/resume. There is no
distinction between an attempt that failed and a run that was aborted by
infrastructure.

**Consequence:** a one-shot qualification run can take days or fail at job 99,
and the one-run rule turns an infrastructure failure into either a lost suite or
99 fabricated failures. The project cannot plan the cost of the measurement it
intends to publish.

**Where it should live:** `docs/infrastructure/compute.md` for capacity and
`docs/evaluation/features/policy-qualification/` for the run protocol and
storage budget.

**Recommendation:** pilot ten jobs end to end and publish the measured time,
memory, storage, and cost; design a shard/merge runner with atomic per-attempt
records; define run states and an abort rule that says whether the suite is
consumed; and reserve capacity for the 1,000-scene corpus as a separate budget.

### SIMA-11 · The report has no identity, custody, or audit procedure

Severity: high

**What the architecture must decide:** what exactly is published, under whose
authority, with what digest, how every figure binds to the artifacts behind it,
how long it is kept, who may read it, and the step-by-step procedure an auditor
follows from a published rate to a raw episode.

**What exists today:** a strong digest chain exists below the report: scene
artifacts are referenced by hash, the episode trace is append-only and
hash-chained, stored results live in content-addressed roots, and the stored-result
set has a root digest (job-record storage (`docs/evaluation/features/job-records/storage.md`),
policy-qualification storage (`docs/evaluation/features/policy-qualification/storage.md`)).
The report carries the revisions and content references to every job record and
trace; a reader CLI rebuilds a stored result.

**What is missing:** a report-level identity and provenance envelope (who ran it,
on what machine and binary set, when, over which root), a signature or attestation
that the published report is the one produced, a retention and access-control rule
for the report and scene artifacts (deferred to P2), and a documented audit
walkthrough that reconstructs the rate, the quotas, the counted set, and the
safety count from the stored bytes. The root digest covers stored results, not the
report, and “publishes” has no defined authority.

**Consequence:** an auditor can read the report’s fields but cannot prove the
report was not edited, cannot establish which run it belongs to, and has no
canonical procedure to reproduce the arithmetic. A manuscript figure can drift
from the stored result while every underlying record remains valid.

**Where it should live:** the policy-qualification report data model and storage
document, plus a published audit script under `scripts/qualification/`.

**Recommendation:** publish a report envelope with a Merkle root over the suite,
manifests, job records, traces, and scene artifacts, signed or attested by the
run owner, carrying the machine and binary set; require every cited figure to
name the report digest; keep the report and its artifacts under a retention class;
and ship one audit CLI and runbook that an independent reader can execute.

### SIMA-12 · The backend contract has no capability declaration or cross-backend qualification

Severity: high

**What the architecture must decide:** what a backend must guarantee beyond the
method names (contact model, friction, compliance, external loads, sensor
channels, determinism level, supported scene features), how a backend declares
what it cannot represent, and what evidence makes two backends comparable.

**What exists today:** `EnvironmentAdapter` fixes reset, observe, step, execute
drive/mast/water, halt, and close; policy and runtime never import a simulator;
every semantic id resolves in the backend; MuJoCo will build physics from
`ResidentialSceneSpec` while Genesis builds from OpenUSD; a per-semantic-id
bounds check compares the two derivations. Genesis is frozen and MuJoCo is not
started. The benchmark already records two backends disagreeing about ground
before physics runs, and a different brush representation.

**What is missing:** a backend capability manifest, a conformance suite any
backend must pass, typed refusal for scene features a backend cannot represent,
and a cross-backend comparison protocol (which scenarios, which tolerances,
which qualitative outcomes, what may differ). “Same contracts” currently means
“same signatures”, not “same physics” or “same result”.

**Consequence:** a future backend can implement every method and produce a
different machine. Migration is a re-proof with no acceptance delta, and a
regression that only exists on one backend has no owner. The bounds check proves
geometry agreement, not dynamics equivalence.

**Where it should live:** `docs/simulation/architecture.md` and
`docs/simulation/backend-mujoco.md`, with a backend-qualification document and a
conformance test tier.

**Recommendation:** add a capability manifest to the backend contract; publish a
conformance suite covering contact, friction, compliance, external loads, sensor
channels, faults, and determinism; require a cross-backend delta report on a
fixed scenario set before a backend may carry a counted attempt; and make an
unsupported feature a typed refusal, not a silent approximation.

### SIMA-13 · The human-expert baseline has no capture, scoring, or fairness protocol

Severity: medium

**What the architecture must decide:** who the expert is, on which jobs, through
which interface, with what information and budget, how the attempt is scored,
and what statistic compares it with the policy.

**What exists today:** the development plan makes step 11 “the rule-based
reference on one side, a recorded human expert on the other”, and says the
owner’s drive sessions are kept as the baseline
(development plan (`docs/development-plan.md`)). The glossary says a recorded
human expert is the job-level comparison because no planning bound knows the best
job. Visual acceptance records owner verdicts.

**What is missing:** the protocol. A person teleoperating the simulated robot on
an easier interface is not the same baseline as a window cleaner on a real site;
the documents do not choose. There is no number of jobs, no matching of the
expert’s jobs to the qualification suite, no information set (does the expert see
the expected outcome or the job checklist?), no budget parity (time, water,
battery, interventions), no inter-rater or repeat rule, and no paired comparison
statistic.

**Consequence:** the baseline can be set after results are seen, measured on
easier scenes, or advantaged by the interface. Step 11 cannot close on evidence,
and a model-backed result has no fair reference point.

**Where it should live:** a baseline protocol under `docs/evaluation/` or
`docs/policy/experiments/`, owned by evaluation, with the recording kept as
stored evidence.

**Recommendation:** pre-register the expert protocol before the runs: the same
manifests, budgets, information set, and success rule; define the interface and
whether it is simulated teleoperation or physical cleaning; record every
intervention; report paired differences with confidence intervals; and state
what the comparison does not prove.

### SIMA-14 · The boundary of what simulation can prove is disclaimed, not owned or enforced

Severity: critical

**What the architecture must decide:** which claims a simulated result supports,
which it never supports, how that limitation travels with the published number,
and what pre-registered transfer evidence would promote a simulated result
toward a physical claim.

**What exists today:** the disclaimer is repeated in several places: the PRD says
simulated success does not prove physical readiness; the simulation epic and
development plan claim no physical readiness and no real cleaning quality; P2
physical work and transfer calibration are separate steps; `CLN-005` and the
cleaning feature exclude real dirt removal; hardware-definition excludes formal
sim-to-real validation. Physical dynamics are “simulator parameters; transfer is
P2”.

**What is missing:** one owned validity-and-limitations document that enumerates
the supported claims and the excluded ones, a requirement that the qualification
report embeds its fidelity revision and limitations block, a rule that a published
rate is cited with its simulator provenance, and a transfer plan with metrics,
job set, and a decision rule for when physical evidence supersedes simulation.
The P2 ladder mixes “90% simulated” with hardware and field-trial work but never
defines the bridge between them.

**Consequence:** the headline 90% can be read as product capability even though
every underlying document disclaims it. The P2 field trial has no pre-registered
comparison, so a failure cannot be attributed to the policy, the scene, or the
simulator, and a success cannot update the simulated claim.

**Where it should live:** a canonical `docs/simulation/validity.md` routed from
`docs/README.md`, referenced by the PRD acceptance section and the P2 plan.

**Recommendation:** publish the validity document as the owner of the boundary;
require the qualification report to carry the fidelity revision, the excluded
phenomena, and the conditions the suite did not cover; pre-register a transfer
experiment on matched jobs with matched metrics; and make any physical claim cite
the transfer result, not the simulated rate.
