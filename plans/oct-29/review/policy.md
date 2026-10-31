# Policy epic review

Eight findings, ranked. Each one names the document, the claim, the consequence
of leaving it, and the alternative I would put to the owner. Where a decision
survives a serious challenge it is recorded as surviving rather than attacked
for effect.

## Status

| Id | State | Where it landed |
| --- | --- | --- |
| POL-1 | Decided (owner, 2026-10-31) | [policy data](../../../docs/policy/data.md#the-data-adequacy-audit) |
| POL-2 | Decided (owner, 2026-10-31) | [the build order](../../../docs/development-plan.md#the-build-order) |
| POL-3 | Decided, agent default | [policy README](../../../docs/policy/README.md#closes-when) |
| POL-4 | Decided, agent default | [architecture flow](../../../docs/policy/architecture.md#flow) |
| POL-5 | Decided (owner, 2026-10-31) | [the paired record](../../../docs/policy/experiments/2026-10-30-paired-prediction-origin-comparison.md) |
| POL-6 | Decided, agent default | [policy ADR 02](../../../docs/policy/ADR.md#02-a-request-names-a-capability-not-a-task), [03](../../../docs/policy/ADR.md#03-the-policy-composes-task-specific-model-backed-predictors) |
| POL-7 | Open | the bound is restated in [cleaning ADR](../../../docs/policy/features/cleaning/ADR.md#open-questions) |
| POL-8 | Open | no re-entry cap in the job workflow yet |

POL-1, POL-2, and POL-5 are owner-confirmed on 2026-10-31. POL-3, POL-4, and
POL-6 are agent defaults recorded the same day and are not owner-verified; each
finding's question says so until the owner confirms it.

## Findings

- POL-1 — policy/data.md "The data-adequacy audit"
- POL-2 — development-plan.md "The build order"
- POL-3 — policy/README.md "Closes when"
- POL-4 — policy/architecture.md "Fast responsibility"
- POL-5 — policy/experiments/2026-10-30-paired-prediction-origin-comparison.md "Method"
- POL-6 — policy/ADR.md 01
- POL-7 — policy/features/cleaning ADR 01 and requirements 6 (CLN-008)
- POL-8 — policy/features/window-order ADR 01 and requirements 4

---

## POL-1 · policy/data.md "The data-adequacy audit": the gate that blocks the whole model programme reads a hand-written empty file

**The claim.** "The audit answers whether the exact data a consumer is about to
use can carry the claim about to be made" (`policy/data.md`, `## The
data-adequacy audit`). The same section records: "The current model-program
audit is recorded in the input-audit experiment; it fails, and no probe is ready
to claim a data basis." `policy/experiments/2026-10-30-model-input-audit.md`
reports the run: 24 findings, exit `1`, and the recipe is a checked-in fixture
pair.

**The objection.** The audited supply is
`tests/fixtures/m10/dqa10-current-source-catalog.json`, whose entire content is
`{"catalog_revision":"m10-dqa10-current-m9-v1","sources":[]}`, and
`dqa10-current-probe-program.json`, whose four datasets each hold
`"samples":[]`. The 14 `SOURCE_MISSING` and 10 `DIVERSITY_INADEQUATE` findings
follow arithmetically from those empty lists. No artifact is opened, no digest
is checked against a file on disk, and no generator run is inspected. So the
audit can only fail because someone wrote an empty declaration, and it can only
pass because someone writes a full one. That is the definition of decoration in
`docs-conventions.md` ("a check that cannot fail is decoration"), and it is
worse than decoration in two directions:

- A real, adequate dataset landing in the tree changes nothing until a person
  edits the catalogue, so the audit *under*-reports.
- Adding rows to the catalogue turns the gate green without a byte of data
  existing, so the audit *over*-reports. The one thing it cannot do is detect a
  real defect in real data.

The documents already disagree about the result, which is what a declaration
checker produces. `policy/data.md` and `policy/experiments/README.md` say the
audit fails; `development-context.md` gap 5 says "The common data audit passes
on the sources it was run against". Both can be written honestly only because
the object being audited is a JSON file with two states. Meanwhile the four
earliest owners the audit names — policy-observation source, training-truth
source, scene-set reservation, episode-capture source — have no row in
`todo/README.md`, so an audit that "stops the downstream work" assigns the stop
to nobody.

Cost of leaving it: the only reason given for steps 12–19 not starting is a
file that contains nothing, and the eventual reason they start will be the same
file containing something. The model programme's data basis will never have
been measured.

**Alternatives.**

- A: make the audit discover and open the artifacts — walk the accepted scene
  manifests, policy observations, and episode traces, hash them, and fail with
  `SOURCE_UNVERIFIABLE` when a declared source cannot be opened at the recorded
  revision. The catalogue becomes an index the audit verifies, not the supply
  itself.
- B: keep the hand-written catalogue but give every row an artifact digest and
  the command that produced it, and require the audit to re-open the artifact;
  a row without an artifact is a failure, not a source.
- C: demote the audit to a planning checklist in `data.md` and delete the
  sentence that says it answers whether the data can carry the claim; then the
  recorded "not run" state of the probes is unexplained again and needs a real
  owner action in `todo/`.

**Question for the owner.** Should the data-adequacy audit verify artifacts on
disk (A), verify a digest-bearing catalogue (B), or stop being described as a
gate (C)?

**Answered (owner, 2026-10-31):** A. The audit builds samples from a fixed seed
range or an exhaustive condition grid, filters them to the consumer's accepted
set, and fails `SOURCE_UNVERIFIABLE` when a declared source cannot be opened at
the recorded revision.
[policy data](../../../docs/policy/data.md#the-data-adequacy-audit) owns it.

**If answered A.** `policy/data.md` gains the discovery rule, the two empty
fixtures are replaced by a scan over real records, the input-audit experiment is
re-run and re-dated, and `development-context.md` gap 5 is corrected in the same
change.

---

## POL-2 · development-plan.md "The build order": none of the seven model replacement steps has a check, and the integrated-policy step has none at all

**The claim.** "Each row is one step in delivery order. The owner column is the
feature whose `testing.md` holds the check" (`development-plan.md`,
`## The build order`), and "Steps 13 to 17 replace individual belief-state fields and
estimators with model-backed output. Each one is checked by a data-adequacy
audit of the exact data it consumes" (`### Reading the table`).

**The objection.** The owner column does not point at a testing document for any
of steps 13–20:

| Step | Claimed owner | What that document holds |
| --- | --- | --- |
| 13, 14, 15, 16 | `policy/perception.md` | prose; not a `testing.md`, and `policy/` has no perception feature |
| 17 | `policy/features/cleaning/testing.md` | the pass, faults, and the water valve; nothing on wind, hose, or brush-contact estimation |
| 18 | `policy/architecture.md` | closed headings `Context`/`Flow`/`Failure behaviour`; no check |
| 19 | `policy/features/navigation/testing.md` | measured chassis motion, not fast embodied action or cleaning supervision |
| 20 | `policy/architecture.md` | no check |

So the seven-step replacement order has no acceptance, and the step that
produces the thing `AUT-009` measures — "the integrated model-backed policy" —
has no named test anywhere. The only check left is the audit of the previous
finding, which cannot fail on a real defect. A step with no check cannot fail and
therefore cannot close; the table claimed a build order it could not verify.

Step 15 is the sharpest case because the requirement is explicit. `prd.md` P0
acceptance says "The policy infers the job site edge with no per-job mapping by
the field technician", which needs the estimated map. The nearest test is
`tests/general/orchestration/test_site_navigation.py`, which injects
`DeterministicOracleSiteGeometryProvider` with `semantic_confidence=1.0`, and
navigation's E2E ("Measured motion visits both poses and returns inside") is
marked *Planned* and proves motion, not inference. No test in the repository
distinguishes an inferred edge from a supplied one, so the map can be declared
delivered while the policy still reads the job specification.

**Alternatives.**

- A: create the missing policy features (`perception`, `estimated-map`,
  `reasoning`), each with a `requirements.md` and a `testing.md` naming an E2E
  after the job outcome it changes, and repoint steps 13–20 at them.
- B: keep the steps but give every one of them a named E2E in
  `evaluation/features/policy-qualification/testing.md`, and change the owner column's
  rule to name the owning document rather than a `testing.md`.
- C: state in `development-plan.md` that the model half of the build order has no
  per-step acceptance and closes only at step 22, and delete the per-step audit
  claim.

**Question for the owner.** Should steps 13–20 get real feature checks (A), a
single shared E2E each in evaluation (B), or an explicit admission that they
close only at the sealed run (C)?

**Answered (owner, 2026-10-31):** C. Steps 13 to 19 are research increments on
one integrated policy, each checked by the data-adequacy audit of the samples it
consumes, and step 20 is the only job-outcome gate. None of the additional
models is a P0 deliverable: each is a candidate lever that may or may not solve
the problem. [the build order](../../../docs/development-plan.md#the-build-order) owns it.

**If answered A.** `docs/policy/features/` gains three feature document sets,
`development-plan.md` and `docs/policy/README.md` repoint their owner links, and
step 15's check must fail when `SiteGeometry` comes from anywhere but an
estimated map.

---

## POL-3 · policy/README.md "Closes when": the epic's exit condition is weaker than the requirement it mirrors

**The claim.** "At least 90% of the counted job attempts on the sealed P0
qualification suite end in job completion, with no critical safety failure
executed, and with no routine human driving, target selection, alignment
confirmation, exception approval, or a confirmation of pane completion during an
attempt."

**The objection.** Compared with `AUT-009` and the acceptance ladder, the
epic's own exit condition drops three load-bearing clauses:

1. **"combined model-backed policy".** The exit condition can be met by the
   oracle-backed reference loop of step 11, which is the exact result
   `prd.md` excludes: "Oracle-backed and fixed reference variants stay
   baselines. They cannot satisfy the 90% model-backed bar." As written the
   policy epic closes on a deterministic demonstration, and nothing in the epic
   says which of `perception.md`'s nine responsibilities must be model-backed
   for the gate to count.
2. **"overall and in every mandatory job condition quota".** `AUT-009` and the
   acceptance section require 90% per quota. The exit condition allows a pass
   with a failing stratum, which is the failure mode `ENV-011` exists to
   prevent ("Aggregation may not hide a failing quota").
3. **the success definition.** "end in job completion" omits every required
   pane complete, no false completion, inside the time/water/battery budget, and
   the safe in-region terminal pose.

An exit condition is a requirement under `docs-conventions.md`, and this one is
the epic's normative closure. A reader who trusts it can close the epic on the
wrong evidence, and a reader who notices the gap cannot tell which of the two
sentences is authoritative.

**Alternatives.**

- A: restore the two missing clauses and replace "end in job completion" with a
  link to the acceptance bullet that defines a successful attempt.
- B: delete the restated numbers and make `## Closes when` a single link to
  `prd.md#the-software-only-policy-acceptance-ladder` plus the epic's own condition that
  the required responsibilities carry a non-oracle origin.
- C: keep the text and add an explicit origin floor, for example "with every
  responsibility `perception.md` marks as required answered by a model-backed or
  hybrid origin on at least one held-out sample".

**Question for the owner.** Should `Closes when` restate the requirement in full
(A), link to it (B), or add an explicit model-backed-origin floor (C)?

**Answered (agent default, 2026-10-31, not owner-verified):** C. `Closes when`
states the acceptance bullet and adds that the target decision and the
execution must be model-backed on every counted attempt, with every other
estimator allowed to be a supporting lever.
[policy README](../../../docs/policy/README.md#closes-when) owns it; owner
confirmation is still outstanding.

**If answered A.** Only `docs/policy/README.md` changes, and the epic README
becomes a faithful restatement of `AUT-009`, `AUT-010`, and the acceptance
section.

---

## POL-4 · policy/architecture.md "Fast responsibility": inference latency never reaches the simulation clock, so "fast" is untestable and the gate never requires it

**The claim.** "Its horizon and cadence are measured against capture, inference,
authorization, and actuator latency" (`### Fast responsibility`). The same
document fixes the clock rule: "Wall-clock inference duration is recorded as a
performance figure and changes nothing about the scene" (`## Flow`).

**The objection.** Those two sentences cancel each other. Because wall-clock
inference changes nothing about the scene, a model that takes five seconds to
answer produces exactly the same scenario outcome as one that takes fifty
milliseconds. Every freshness rule in the system — the runtime's `0.5 s`
command staleness, `NavigationPolicyConfig`'s `0.5 s` geometry and localization
age, the belief-state expiry — is measured in simulation time, which does not
advance while the model runs. So the "fast" responsibility is defined by a
cadence no document states, measured against a latency the simulation cannot
observe, and separable from the slow responsibility only by the name of its task
type.

The consequence is the same as the previous finding seen from the model side:
`AUT-009` can be met by a policy that could never run on the robot. The paper
lists latency as a strongly weighted deployability metric ("Latency (which is
strongly used for real-world deployability)"), `prd.md` `ENV-007` requires the
qualification set to *report* action latency, and the real-model-probes record
lists "a slow policy whose latency rules it out of any control loop" as one of
the failures the probe exists to find. Reporting is not gating, and the build order
has already committed to step 19 ("Fast embodied action and cleaning
supervision", P0) before that probe has run. If the probe finds that a fast
model cannot answer inside the runtime's window, no rule in the plan says what
happens to step 19.

This also answers the "could one model do the whole job" question: in simulation,
yes — a single slow model that answers every task type scores identically to a
fast/slow pair, unless latency is injected or gated.

**Alternatives.**

- A: state a latency budget for the fast responsibility (a wall-clock p95 and the
  input size it is measured over), make the qualification harness charge a
  declared inference latency into the simulation clock, and make step 19 fail
  when it is exceeded.
- B: remove the fast model responsibility from P0. The fast path stays the
  deterministic controller, the model-backed origin works at the slow rate and
  the pane/approach rate, and the plan says so.
- C: keep the split and state in `policy/architecture.md` and the acceptance
  section that P0 measures no latency, with the latency claim deferred to P2 —
  then delete the latency sentence from the fast responsibility so the document
  stops asserting a property nothing checks.

**Question for the owner.** Should the fast responsibility be gated on a measured
latency budget (A), dropped from P0 in favour of a deterministic fast path (B),
or explicitly declared outside what P0 measures (C)?

**Answered (agent default, 2026-10-31, not owner-verified):** A, re-expressed.
Inference runs asynchronously and the model answers with an action chunk — π0.5
emits 50 steps, about 1 s — whose next chunk is generated while the current one
executes, so latency is absorbed at a chunk boundary rather than setting a
decision rate. In simulation the run waits at that boundary, so the trajectory
is unchanged and the wall time is capped at about 1.4 to 2.5 times real time. The
record carries the wall-clock latency, the simulated time it spanned, the chunk
length, and the continuity. The planning envelope is `400` to `700 ms` per call
(owner estimate, 2026-10-31); a call that outlives its chunk produces a bounded
hold or stop, not a stretched decision.
[architecture flow](../../../docs/policy/architecture.md#flow) owns it; owner
confirmation is still outstanding.

**If answered A.** `policy/architecture.md`, `development-plan.md` step 19, and
`evaluation/features/policy-qualification/testing.md` gain the budget and the injection
rule; `policy/experiments/2026-10-30-real-model-probes.md` becomes the record
that sets it.

---

## POL-5 · policy/experiments/2026-10-30-paired-prediction-origin-comparison.md "Method": the preregistered comparison forbids the candidate from controlling the robot and then asks what the job outcome was under it

**The claim.** "Candidate output is comparison-only in this measurement: it may
not control the robot." Five results are then recorded per pair, the fifth being
"What the job outcome was under each" (`## Method`). The record is a
preregistration: "The design is fixed here so the first run cannot choose its own
comparison after seeing the answers."

**The objection.** Results 1–4 are measurable from a shadow invocation. Result 5
is not: if the candidate never controls the robot there is no job outcome under
the candidate, and the only outcomes that exist are the baseline's. The record
even motivates the comparison by the outcome — "Both are chosen because a
difference there changes which window is attempted and how long the job takes,
which is a product outcome rather than a metric" — so the one result that
decides whether the model is worth its cost is the one the method excludes.

This is a preregistration defect, which is the cheapest kind to fix and the most
expensive to discover later. At the first run the choice will be between
reporting "not measurable" for result 5, which makes the experiment unable to
answer its own question, and quietly letting the model control an attempt, which
breaks the rule the record says cannot be changed after seeing answers. Neither
is a measurement.

**Alternatives.**

- A: allow a counterfactual shadow rollout — duplicate the scene state at the
  decision point, run the baseline and the candidate branch from identical
  revisions, and record both job outcomes with the branch point and digests.
- B: delete result 5 and narrow the record's question to "did the answer change
  a decision the runtime would have accepted"; the job-outcome claim then moves
  to the qualification suite.
- C: preregister two attempts per scene, one controlled by each origin, both
  counted, with the candidate attempt explicitly excluded from `AUT-009`.

**Question for the owner.** Which of A, B, or C should the paired comparison
use to obtain a job outcome for the candidate origin?

**Answered (owner, 2026-10-31):** B. The record answers whether the answer
changed a decision the runtime would have accepted, and drops the job-outcome
result; that claim moves to the qualification suite. Two origins cannot both
drive and both produce an episode. [the paired record](../../../docs/policy/experiments/2026-10-30-paired-prediction-origin-comparison.md)
owns it.

**If answered A.** This record gains the rollout procedure and its digests;
`policy/architecture.md` gains the "branch from one revision" requirement; the
evaluation record schema in `evaluation/features/job-records/data-models.md`
gains the branch-point field.

---

## POL-6 · policy/ADR.md 01: five task types cover six of the nine responsibilities the epic requires, and the request has no data model at all

**The claim.** "The task is one of five named types: `perception_2d`,
`spatial_3d`, `slow_reasoning`, `fast_navigation`,
`fast_alignment_cleaning`" (policy ADR 01). `PredictionRequest` is indexed as a
policy-owned data model in `general-architecture/data-models.md` with owner
`policy/architecture.md`.

**The objection.** Two problems, one of enumeration and one of ownership.

*Enumeration.* `perception.md`'s closing table requires a model-backed
responsibility for nine rows: 2D perception, 3D detection, identity, estimated
map and localization, terrain and support, pane completion, wind, brush contact,
hose and water. 2D maps to `perception_2d`, 3D/identity/map/terrain map to
`spatial_3d`, pane completion to `perception_2d` or
`fast_alignment_cleaning` — that is six. Wind ("a `MODEL` or `HYBRID` origin
fusing the available sensors"), brush contact ("a `MODEL` or `HYBRID` origin"),
and hose and water ("a `MODEL` or `HYBRID` origin for the inferred fields") name
no task type at all. Either those three are not model-backed, which contradicts
`perception.md`, or the task enum is already incomplete before the interface it
is supposed to freeze has been probed. The five types also mix four different
axes — modality (`perception_2d`), space (`spatial_3d`), rate (`slow_`,
`fast_`), and job responsibility (`fast_alignment_cleaning`) — so a sixth
responsibility can only be added by widening a rate bucket, which is how the
three missing rows would silently be squeezed into `spatial_3d`. The ADR's own
open question already asks whether a task should carry a capability list
instead; the missing three rows are the evidence that it should.

*Ownership.* A `PredictionRequest` has no fields anywhere. It has no
`data-models.md`, no feature, no class: `rg PredictionRequest src/` returns
nothing, and the only record of its identity is `InvocationResult.request_digest`
in `evaluation/evidence/policy_evidence.py`. The consumer documents the
producer's model — `evaluation/features/job-records/data-models.md` is the only
place that says an invocation carries `request_id`, `request_digest`,
`invocation_id`, `invocation_digest`, and the origin — which inverts the rule
that "data models are owned by their producer". The model that every probe is
meant to validate therefore cannot be validated: there is nothing to fail.

**Alternatives.**

- A: replace the task enum with a capability list, one entry per row of
  `perception.md`, and make the output form the only per-request choice.
- B: keep the flat enum, add `wind_estimate`, `contact_judgement`, and
  `hose_water_estimate`, and accept five becomes eight.
- C: keep five types and move wind, brush contact, and hose/water to
  non-model-backed in `perception.md` and the acceptance ladder.

And in all three cases, give `PredictionRequest` a home: a policy
`data-models.md` or a `perception` feature's `data-models.md`, with fields, slot
statuses, digest rule, and invariants, and move the field list out of the
evaluation document.

**Question for the owner.** Should the request name capabilities instead of tasks
(A), grow to eight task types (B), or drop three responsibilities from
model-backed (C)?

**Answered (agent default, 2026-10-31, not owner-verified):** A. A request names
a capability from [perception](../../../docs/policy/perception.md), not one of
five task types. The policy is a composition of task models, and within a role
one model answers until a measured failure forces a second.
[policy ADR 02](../../../docs/policy/ADR.md#02-a-request-names-a-capability-not-a-task)
and [03](../../../docs/policy/ADR.md#03-the-policy-composes-task-specific-model-backed-predictors)
own it; owner confirmation is still outstanding.

**If answered A.** Policy ADR 01 is narrowed to the envelope and the digest
rule, `perception.md`'s rows become the capability list, the input-audit
experiment's four probes become one-per-capability, and `PredictionRequest`
gains a data model document.

---

## POL-7 · policy/features/cleaning ADR 01 and requirements 6 (CLN-008): the 25% box and the "two extra passes" are owned by no document, stated two ways, and enforced by the scene generator

**The claim.** "One axis-aligned region wholly inside the cleanable pane, at
most 25% of its area, one active at a time, at most two extra passes for the same
region" (`features/cleaning/requirements.md`, requirement 6). The feature README
says "one box wholly inside the cleanable pane, covering at most 25% of it, one
active at a time, at most two extra passes in a pane attempt"; `testing.md` says
"gets at most two passes; a third request is refused". `prd.md` `CLN-008` says
"the same region gets at most two extra passes in a pane attempt".

**The objection.** Three costs, all real:

1. **Per-region or per-pane?** `requirements.md` and `prd.md` bound passes *per
   region*; the README, ADR 01, and `testing.md` bound them *per pane attempt*
   ("a third request is refused"). With per-region semantics a pane can receive
   an unbounded number of boxes, each twice; with per-pane semantics only one
   region can ever be re-cleaned. The documents do not say which, and the answer
   changes whether a dirty pane is ever finished.
2. **The number has no owner.** `25%` appears in `prd.md`, in the cleaning
   requirements, in `perception.md`, and as a hard validator in the scene
   generator (`PaneSoilingRegion.area_fraction > 0.25` raises
   `PANE_SOILING_REGION_AREA_EXCEEDED`, sourced in the code comment to a task
   id, not to a requirement). No derivation is given: no brush width, no water
   budget, no time budget, no field observation from a cleaning company. The
   cleaning ADR's own open question admits it ("is a number to derive from brush
   width and water budget").
3. **The generator makes the bound untestable.** `soiling.py` emits up to five
   separate regions on a `HEAVY_FILM` pane (sizes `0.10`–`0.24` each) and one
   `0.18`–`0.22` region for an `ADHERED_SPOT`, and every cleanable pane of a
   selected window gets the same class. So an over-size region cannot occur in
   generated or qualification data, and the acceptance case "a region larger
   than 25% is refused" (`cleaning/testing.md`) can only ever be exercised by a
   hand-built fixture. Meanwhile a `HEAVY_FILM` pane carries five distinct
   soiled regions and the contract allows at most two passes, so under the
   per-pane reading four of the five are unreachable by construction — the one
   case the pipeline was built for is the one it cannot finish.

For a cleaning company the question is not academic: 25% of a large upper pane
is a small bird-dropping cluster, and the honest field answer may be "clean the
whole pane again". That is a product decision, not an implementation detail.

**Alternatives.**

- A: per-pane cap of two extra passes total, no per-region allowance — matches
  the README and `testing.md`, and one number governs the loop.
- B: keep two passes per region and add an explicit per-pane box cap and a
  per-pane extra-area cap; state both in `CLN-008`, and relax the generator's
  `0.25` validator so over-size conditions exist in the data.
- C: derive the bound in a named experiment from brush width, water budget, and
  job time, move the number out of `prd.md` into that record, and let
  `CLN-008` link to it.

**Question for the owner.** Is the two-pass budget per pane or per region, and
does the owner accept 25% as the product number or want it derived (C)?

**Still open (owner, 2026-10-31).** The bound is restated in the cleaning ADR's
open questions; neither the scope nor the number is decided.

**If answered A.** `prd.md` `CLN-008`, the cleaning requirements, ADR 01,
`perception.md`, and `testing.md` all read "two extra passes in a pane attempt",
and the generator's region sizes are re-tuned to that budget.

---

## POL-8 · policy/features/window-order ADR 01 and requirements 4: `SECOND_PASS` has no cap, so a pane the policy never accepts can be re-entered until the external time budget kills the job

**The claim.** "A `SECOND_PASS` pane that returns to the open set after the
pending panes, so a first pass over the job is not interrupted, and without
losing what the first pass recorded" (`requirements.md`, requirement 4). The
next pane is chosen from `PENDING` and `SECOND_PASS` panes (invariant 4).
`policy/architecture.md` asserts that replanning is bounded: "Each attempt
carries a recovery budget, a horizon, and a termination condition. When the
budget is spent, the outcome is a skip, a request for a remote supervisor, a
manual-clean record, or an autonomous incomplete job, not an unbounded retry."

**The objection.** The bound is asserted in the epic architecture and exists
nowhere else. `JobWorkflow.next_pane` (`orchestration/jobs/sequencing.py`) puts
every `SECOND_PASS` pane back in the candidate set on every call, with no count,
no budget, and no terminal transition; `record_result` accepts `SECOND_PASS` as
a durable status and the pane is eligible again immediately. So a
model-backed pane-completion estimator that keeps judging "not done" produces an
unbounded loop until something outside the policy ends the attempt — and under
the P0 rules a timeout or a safe autonomous-incomplete outcome counts as a
failed attempt.

The loop is invisible in the record: `JobSummary` counts
`second_pass_panes`, but `intervention_count` excludes them and
`estimated_runtime_s` sums only `COMPLETE` and `MANUAL_CLEANED` panes, so a job
that spent its budget cycling one pane reports no intervention and no runtime.
There is no recovery-budget field in `JobPane`, `JobSummary`, or the job record,
so the "recovery budget" of `architecture.md` has no home to live in and no
test that could fail.

**Alternatives.**

- A: cap re-entry at one `SECOND_PASS` per pane, then force `COMPLETE`,
  `SKIPPED`, or `FAILED` with a reason, and surface the cap in the summary.
- B: add a per-pane recovery budget to the job record (attempts, extra passes,
  and elapsed simulation time), have `next_pane` refuse a pane whose budget is
  spent, and make the refusal a named reason code.
- C: delete `SECOND_PASS` from the open set and express every re-clean as the
  bounded box inside one pane attempt (which is the previous finding's contract).

**Question for the owner.** Should re-entry be capped (A), budgeted in the job
record (B), or removed in favour of the in-attempt box (C)?

**Still open (owner, 2026-10-31).** No re-entry cap exists in the job workflow
yet.

**If answered A.** `window-order/requirements.md`, its data model invariants,
`JobWorkflow`, and `window-order/testing.md` gain the one-re-entry rule and a
summary field that reports it.

---

## No challenge

- **`policy/features/cleaning/ADR.md` 01 — the mounted-cleaning executor owns
  mast motion.** This survives the strongest version of the objection. The paper
  says it directly: "much of movement can be done using more deterministic
  mapping — the large model doesn't have to compute or command every stroke of
  the brush or every movement" (`paper/window-cleaner-paper.tex`). The decision
  is paper-faithful and the rejection of learned cleaning trajectories is
  argued, not assumed. Its real consequence is not a defect in this ADR but a
  burden shifted to the gate: what remains model-backed is perception, the map,
  and planning, so the gate must say which of those is mandatory (see the
  `policy/README.md` finding) — otherwise the paper's sentence is satisfied by
  a deterministic policy that happens to contain one detector.
- **`policy/features/navigation/ADR.md` 01 and 02 — one job site frame, and a
  refused trajectory pauses in place.** Both are cheap, checkable, and
  safety-bearing; the code implements both (`DeterministicNavigationGate`, the
  `FRAME_MISMATCH` and buffer reasons), and `MOB-014`/`MOB-015` support the
  refusal over a fallback route. The open question about a bounded retreat is a
  real question, honestly recorded.
- **`policy/features/window-order/ADR.md` 01 — a stable cost ordering over an
  append-only record.** The ordering, the event-per-transition rule, and replay
  are implemented and tested (`tests/general/orchestration/test_job_workflow.py`)
  and the rejected alternatives are the ones a reader would otherwise propose.
  Only the re-entry bound is missing, which is the separate finding above.
- **`policy/features/cleaning/ADR.md` 02 — water only inside an authorized
  pass.** No challenge: the failure it prevents (water on an unseated head) is
  concrete, the resume rule is stricter than the obvious alternative, and the
  open question about manual rinse with `OPR-002` is the right question to
  leave open.
- **The practice in `policy/experiments/README.md` of recording a
  preregistration with no numbers.** This is correct and should not be
  softened. The problem is the one record that *did* run (the audit), not the
  two that did not.
