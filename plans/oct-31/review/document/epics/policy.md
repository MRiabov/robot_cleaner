# Policy epic audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 7 mechanical findings and 8 findings that need a
decision or the owner's attention.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).

# Policy documentation audit

Scope: every document under `docs/policy/`, cross-checked against
`src/robot_cleaner/policy/`, `src/robot_cleaner/contracts/`,
`tests/general/policy/`, `tests/qualification/policy/`, `tests/fixtures/m10/`,
`scripts/qualification/`, `config/`, and the `CLN-`, `MOB-`, and `AUT-`
requirements in `docs/prd.md`. Read-only audit; no repository files were changed.

### POL-1 · The input-audit record presents an empty catalogue as a supply measurement
Class: OPEN
Where: docs/policy/experiments/2026-10-30-model-input-audit.md:85 (also :58, :91; docs/policy/experiments/README.md:21)
Claim: "This experiment record measures the supply, not a model-backed capability. It
shows that the current scene and policy-observation work cannot yet carry a
probe claim, and it says which source has to change."
Problem: the source catalogue is `{"catalog_revision": "...", "sources": []}` and
the probe programme's four datasets all have `"samples": []`. The 24 findings are
therefore produced by an empty declaration, not by inspecting any source. The
record's conclusion that the current scene and policy-observation work cannot
carry a probe claim is unsupported: the audit never opened any of that work.
`docs/policy/data.md:190-192` says the audit "fails on an empty sample set", which
is accurate, but the experiment record turns that into a finding about the work.
The numbers and digest reproduce exactly, so the defect is the interpretation, not
the reproducibility.
Evidence: read `tests/fixtures/m10/dqa10-current-source-catalog.json` (60 bytes,
`sources: []`), `dqa10-current-probe-program.json` (all four samples empty), and
`dqa10-current-audit-report.json`; ran the documented invocation and reproduced
`passes=false digest=e6028b...` and a byte-identical report; inspected
`scripts/qualification/audit_probe_data.py:26-36`, which reads the two fixtures.
Fix options: (A) keep the record as a placeholder and rewrite the conclusion:
"The checked-in catalogue is empty, so the 24 findings only confirm that no source
has been entered for audit. This run says nothing about the scene or
policy-observation work; the replacement audit is owned by policy todo (`../todo.md`)."
Also change `experiments/README.md:21` to "Run against an empty catalogue; not a
supply measurement." (B) delete the record until the sample-building audit exists
and leave only the TODO. Recommendation: A; it preserves the reproduction while
stating the limit honestly.
Confidence: high

### POL-2 · The audit rule says it builds samples, but the checked-in audit trusts a declaration
Class: OPEN
Where: docs/policy/data.md:132 (also :150; scripts/qualification/audit_probe_data.py:26-36)
Claim: "The audit builds the set it judges; it does not read a declaration of it."
and "A field a producer can set to the passing value is not a measurement: the
audit computes the condition from the stored files and does not read a boolean
that defaults to `true`."
Problem: both `audit_probe_data.py` and `audit_downstream_data_supply.py` validate
a `DataSourceCatalog` JSON and audit that declaration. `probe_adequacy.py` trusts
`maturity`, `acceptance_evidence_reference`, `repeatable_generation`, and
`view_isolation_verified`; it never opens the declared evidence. The test
`test_complete_accepted_portfolio_passes_and_serializes_deterministically` builds
sources with `evidence://accepted/...` references that do not exist and the audit
passes. So the audit can pass on a hand-written catalogue, exactly what
`data.md` forbids. `SOURCE_UNVERIFIABLE`, named at `data.md:145-146`, is not in
`DataAdequacyFailureCode` or `ProbeAuditFailureCode`; no code path emits it.
Evidence: read `evaluation/data/data_adequacy.py:16-25`,
`evaluation/data/probe_adequacy.py:74-91,412,470`, and both qualification
scripts; ran `uv run --locked pytest -q tests/general/evaluation/test_probe_data_adequacy.py`
(17 passed), including the accepted-portfolio test.
Fix options: (A) implement the seed/grid sample-building scan and the
`SOURCE_UNVERIFIABLE` check before any probe claim (this is the policy todo row).
(B) reword `data.md` now to describe the current check as a declaration preflight,
mark the sample-building audit as planned, and either add `SOURCE_UNVERIFIABLE` to
the failure enums or remove it from the doc. Recommendation: B immediately and A
before the first real probe; a declaration must not be reported as an audit.
Confidence: high

### POL-3 · Cleaning integration tests are described as using the real stability evaluator and a fixed-seed scene
Class: BUG
Where: docs/policy/features/cleaning/testing.md:9
Claim: "These run `PaneCleaningWorkflow` against the real runtime controller, the real
stability evaluator, and a fixed-seed scene, in
`tests/general/orchestration/test_pane_cleaning_workflow.py`."
Problem: the named test builds `FakeEnvironment`, `FakeSimulationClock`,
`FakeCleaningSafetyGate`, and a literal `PaneTarget`; it does use the real
`RuntimeController`, but it never constructs the real stability evaluator and
never uses a seed. The document therefore presents a fake-gated workflow test as
a stability/mechanism proof. `verification.md:26` correctly says the cleaning pass
was never delivered, so the two documents disagree about what the test proves.
Evidence: opened `tests/general/orchestration/test_pane_cleaning_workflow.py:1-72`;
`policy/cleaning/safety.py:71-102`; no `StabilityEvaluator` import in the test.
Fix: replace the claim with the test's real composition:
```text
These run `PaneCleaningWorkflow` against the real runtime controller, a fake
environment and clock, a fake cleaning safety gate, and the fixed test pane, in
`tests/general/orchestration/test_pane_cleaning_workflow.py`. The real stability
evaluator and a fixed-seed scene are not exercised here; the end-to-end pass
below is where they belong.
```
Confidence: high

### POL-4 · Navigation verification cites a manual smoke that disclaims route execution
Class: BUG
Where: docs/policy/features/navigation/verification.md:24 (also testing.md:8-10)
Claim: "`scripts/robot/control_final_scene.py` drives by hand in the integrated scene,
which reaches the job site edge and the stop."
Problem: the script's own `claim_boundary` says "Manual interaction, route
execution, cleaning contact, policy behavior, M8 acceptance and M9 acceptance are
not evaluated." It runs a straight/curved manual smoke and a measured stop; it has
no site-edge check. `testing.md:8-10` also says the integration tests run against
a "fixed-seed job site", but the four tests use a literal `site()` and a
`FakeEnvironment`; the first test asserts the workflow sets localization to the
target on command acknowledgement (`authorization.py:312-317`). The only measured
motion test is the planned E2E.
Evidence: opened `scripts/robot/control_final_scene.py:172-231`;
`tests/general/orchestration/test_site_navigation.py:45-114`;
`policy/navigation/authorization.py:274-318`; ran the navigation tests (5 passed).
Fix: replace the verification claim:
```text
`scripts/robot/control_final_scene.py` drives by hand in the integrated scene
and proves bounded manual drive and a measured stop. It does not test the job
site edge, an autonomous route, or a policy decision; its own claim boundary
excludes route execution. There is no entry point for an autonomous route,
because the route was never delivered.
```
and replace the testing.md setup:
```text
These run `SiteNavigationWorkflow` and `DeterministicNavigationGate` against a
fixed test site, a fake environment, the real runtime controller, and the real
event sink, in `tests/general/orchestration/test_site_navigation.py`. The route
is a straight command-acknowledged segment; measured chassis motion is the
planned end-to-end test below.
```
Confidence: high

### POL-5 · Window-order testing.md misdescribes the fixture, the replay test, and a window outcome
Class: BUG
Where: docs/policy/features/window-order/testing.md:16 (also :35, :59)
Claim: "A job with four panes across two windows, one pane marked unreachable, distinct
priorities, and distinct travel and mast-reposition costs. A real `EventLog`."
Problem: `test_job_workflow.py::job()` has four panes across **three** windows
(`window.a`, `window.b`, `window.c`); priorities are `2,2,1,9` and travel costs
are `3,1,1,0`, so neither is distinct. The test is valuable precisely because it
exercises the tie-breakers, which the document says it does not. The replay test
does not write or read a JSONL file: it replays
`tuple(workflow.event_log.events)` in memory and writes only `job-summary.json`.
The refused-pane Verify is not only unasserted, it is wrong: with `pane.a` still
`PENDING` in `window.a`, invariant 5 returns `PENDING` for the window, not
`SKIPPED`. The test asserts neither the window status nor the intervention count.
Evidence: opened `tests/general/orchestration/test_job_workflow.py:19-75,97-116,174-189`;
ran the test file; ran a direct `JobWorkflow` reproduction that printed
`window.a PENDING skipped 2 interventions 2` after skipping `pane.b`.
Fix: three exact replacements:
```text
old: A job with four panes across two windows, one pane marked unreachable, distinct
     priorities, and distinct travel and mast-reposition costs. A real `EventLog`.
new: A job with four panes across three windows, one pane marked unreachable, a
     repeated priority and a repeated travel cost so the tie-breakers are exercised.
     A real `EventLog`.
```
```text
old: A finished job whose event stream has been written to a JSONL file.
new: A finished job whose events are held in the real `EventLog`; this test does
     not write or read the JSONL stream.
```
and in the same test's Exercise, replace "Read the events back and rebuild the
workflow from them." with "Rebuild the workflow from
`tuple(workflow.event_log.events)`."
For the refused-pane Verify, replace "The window that contains the refused pane
reports `SKIPPED` rather than `COMPLETE`, and the intervention count includes it."
with "The window remains `PENDING` while another pane in it is still pending; the
summary counts the refused pane as skipped." Then add the missing window-status
and intervention assertions to the test if the acceptance is meant to cover them.
Confidence: high

### POL-6 · ADR 02 replaced the task with a capability, but the request and todo still say task
Class: BUG
Where: docs/policy/architecture.md:227 (also docs/glossary.md:1008; docs/policy/todo.md:7)
Claim: "each it cannot, the typed task, and the forms its answer may take."
Problem: ADR 02 (2026-10-31) decided that a `PredictionRequest` names one
capability and superseded the five task types. Architecture line 227 still says
"the typed task", eight lines before line 235 says "A request names one
capability". The glossary still says "the typed task". The policy todo row
validates the superseded ADR 01 and "task variants" instead of ADR 02 and
capabilities, and the second todo row carries a dangling `(review POL-1)` that no
document defines. The decision is therefore not applied in the documents that
define the contract, and one ledger row points at an entry that no longer holds.
Evidence: opened `ADR.md:6-61`, `architecture.md:222-246`, `glossary.md:1005-1010`,
`todo.md:7`; `rg` found "the typed task" in both architecture and glossary.
Fix:
```text
old (architecture): each it cannot, the typed task, and the forms its answer may take.
new (architecture): each it cannot, the capability, and the forms its answer may take.
```
```text
old (glossary): may use and the reason for each it cannot, the typed task, and the forms its
     answer may take.
new (glossary): may use and the reason for each it cannot, the capability, and the forms its
     answer may take.
```
```text
old (todo): | Prediction request probes | Validate policy ADR 01 (`ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task`) against real model-backed origins: input history length, input media, task variants, latency, and output limits. Revise the entry if an origin cannot use detached input or a task needs unrelated optional fields. | The prediction request contract |
new (todo): | Prediction request probes | Validate policy ADR 02 (`ADR.md#02-a-request-names-a-capability-not-a-task`) against real model-backed origins: input history length, input media, capability variants, latency, and output limits. Revise the entry if an origin cannot use detached input or a capability needs unrelated optional fields. | The prediction request contract |
```
Also delete `(review POL-1)` from the second todo row; no `POL-1` is defined
anywhere in the repository.
Confidence: high

### POL-7 · Cleaning says it starts after MAST_OPERATION; the workflow starts in STABILIZING and enters it
Class: BUG
Where: docs/policy/features/cleaning/README.md:12
Claim: "Once the runtime accepts a pane target and enters `MAST_OPERATION`, this feature
owns the motion."
Problem: `PaneCleaningWorkflow.start` requires `WorkflowState.ASSISTED` and
`PhysicalMode.STABILIZING`; `advance()` then calls `_enter_mast_operation`, which
runs the safety check and transitions the runtime to `MAST_OPERATION`. The feature
does not start after `MAST_OPERATION`; it is the code that enters it. A caller
following the README would set the wrong precondition and the workflow would
refuse to start.
Evidence: opened `orchestration/jobs/pane_cleaning.py:93-107,215-221` and
`tests/general/orchestration/test_pane_cleaning_workflow.py:36-52`.
Fix:
```text
old:
Once the runtime accepts a pane target and enters `MAST_OPERATION`, this feature
owns the motion. It generates every mast reference, chooses the safe
interruption point, and decides when the pass is done.

new:
The feature starts from `ASSISTED` with physical mode `STABILIZING`, passes the
stability check, takes the runtime into `MAST_OPERATION`, and from then owns the
motion. It generates every mast reference, chooses the safe interruption point,
and decides when the pass is done.
```
Confidence: high

### POL-8 · Policy README's tier table omits the P0 partial-credit and P2 per-quota bars
Class: OPEN
Where: docs/policy/README.md:60
Claim: "The tier rate is the acceptance; the composition is the cheapest hypothesis that
can reach it." The table gives P0 as `30 %` of `EASY` jobs and P2 as `90 %` of the
mixed suite.
Problem: `prd.md`'s ladder makes P0 "30% complete **or** 80% of the required,
reachable, in-scope panes complete in 70% of jobs", P2 "90% overall **and in every
mandatory job condition quota**", and attaches the every-tier rules: safety, no
false completion, terminal pose, one recorded attempt. "The tier rate is the
acceptance" is false, and the table omits the alternative and the quota rule. A
reader of the policy docs alone would measure the wrong thing at P0 and P2.
Evidence: `docs/prd.md:304-350`, `AUT-009` at :221, `AUT-011` at :223;
`docs/evaluation/features/policy-qualification/requirements.md:20`.
Fix options: (A) delete the "tier rate is the acceptance" sentence and the rate
column; link to `../prd.md#the-software-only-policy-acceptance-ladder` and keep the
table as a cost composition. (B) restate the bars: P0 add "or 80% of required,
reachable, in-scope panes in 70% of jobs"; P2 add "overall and in every mandatory
job condition quota"; add "the every-tier rules in [the ladder] also apply."
Recommendation: A, because `docs/prd.md` owns acceptance and the policy README
should not fork it; if the table stays, B.
Confidence: high

### POL-9 · Window order calls its `JobSummary` a "job record", which is a different model owned by evaluation
Class: OPEN
Where: docs/policy/features/window-order/README.md:6 (also requirements.md:5 and architecture.md:281)
Claim: "...and the job record a finished job leaves."
Problem: the feature produces `JobSummary` (`data-models.md:44`,
`job-summary.json`), while the glossary defines "job record" as `JobEvaluation`,
one durable row per attempt, owned by evaluation (`glossary.md:1593-1604`).
`JobSummary` has no attempt accounting, no faults, and no runtime; `LOG-002`'s
"job record holds ... faults, runtime" is not met by it. Calling both "job record"
is a homonym and leaves the policy feedback loop's write target ambiguous.
Evidence: `contracts/jobs/job.py:81-96`; `orchestration/jobs/sequencing.py:88-128`;
`evaluation/evidence/policy_evidence.py:454` (`JobEvaluation`); glossary.
Fix options: (A) rename in policy docs: README "job summary", requirements
"terminal job summary", architecture "through the job summary owned by window
order"; reserve "job record" for `JobEvaluation`. (B) decide `JobSummary` is the
job record and change the glossary/evaluation naming. Recommendation: A; the
generated file is already `job-summary.json` and the glossary already assigns
`JobEvaluation`.
Confidence: high

### POL-10 · Navigation says window order supplies approach poses; it does not
Class: BUG
Where: docs/policy/features/navigation/README.md:49 (also file-trees.md:38)
Claim: "The window approach poses that window order supplies for the panes it selects."
Problem: `CleaningJob` and `JobPane` have no approach pose; window-order's
data-models and file-trees list no `WindowApproachPose`. The two-window scenario
defines a hardcoded `_approach_poses()` dictionary, and the navigation workflow
takes a `WindowApproachPose` argument. No code path produces an approach pose
from window order. The document sends a consumer to a field that does not exist.
Evidence: `contracts/jobs/job.py:21-53`; `contracts/jobs/navigation.py:57-65`;
`orchestration/scenarios/site_navigation.py:428-436`; window-order data-models.
Fix:
```text
old (README):
- The window approach poses that window order supplies for the panes it selects.

new (README):
- The window approach poses that the caller maps from the scene's pane surface
  and job specification; window order selects the panes and supplies their ids,
  not the poses.
```
```text
old (file-trees):
- The window approach poses that window order supplies, and the job order it
  drives against.

new (file-trees):
- The window approach poses that the caller maps from the scene's pane surface,
  and the job order window order supplies.
```
Confidence: high

### POL-11 · Cleaning requirements claim pane-edge finding and list P2 behaviours with no acceptance
Class: OPEN
Where: docs/policy/features/cleaning/requirements.md:15
Claim: "[ARM-010] The robot finds the pane edges and generates the mounted cleaning
motion inside the validated operating domain."
Problem: the same document's Out of scope says "Pane detection and target
selection. Perception and the oracle-backed reference own them" (lines 96-97).
The cleaning feature receives a `PaneTarget` from `PaneTargetProvider`; it does not
find pane edges. The ARM-010 row therefore contradicts the feature boundary. In
addition, CLN-006 (rinse/scrub/extra-dirty), CLN-007 (water estimate and warning),
and CLN-001/002 (vehicle/tank supply) have no acceptance case and no test; the
data model has no cleaning-mode field and `JobSummary` only sums water over
completed panes, not a per-job shortfall warning.
Evidence: opened cleaning requirements, data-models, `pane_cleaning.py` (no mode
field), and `job.py` summary.
Fix options: (A) rewrite ARM-010 to the part cleaning owns: "The robot generates
the mounted cleaning motion inside the validated operating domain; it consumes
pane geometry from the target provider and does not find the edges." Add
acceptance cases for CLN-006/007 (mode selection and water-shortfall warning), or
move those P2 requirements to a planned P1/P2 feature. Recommendation: A; a
requirement must not contradict its own out-of-scope section.
Confidence: high

### POL-12 · Navigation lists obstacle avoidance and manual transit but has no acceptance for either
Class: OPEN
Where: docs/policy/features/navigation/requirements.md:17-18
Claim: "MOB-016 ... local manual transit ... rebuilt and validated work region before
autonomy resumes." / "[AUT-008] The robot navigates between windows and avoids
obstacles under supervision."
Problem: the acceptance section covers frames, no-go regions, confidence and
staleness, the stop buffer, and fault stops. It has no scenario for a dynamic
obstacle or for manual transit and work-region rebuild. The feature's geometry is
static `stay_region`/`no_go_regions`; there is no obstacle data model or
manual-transit runtime event. MOB-016 is P1 while the feature is on the P0
navigation step, and the README says local manual transit is outside this feature.
The requirements table therefore promises behaviour the feature neither owns nor
tests.
Evidence: navigation requirements 14-19 and acceptance 40-87;
`contracts/jobs/navigation.py` has only polygons; `authorization.py` has no
dynamic-obstacle path.
Fix options: (A) remove MOB-016 and AUT-008 rows, keep the P0 feature scoped to
the static job site edge, and add a dynamic-obstacle requirement only when
perception supplies one. (B) keep them and add acceptance cases plus a dynamic
obstacle data model and a manual-transit event. Recommendation: A for MOB-016
(P1, not this feature); for AUT-008, add a static-obstacle no-go acceptance now
and a dynamic-obstacle case when the estimated map exists.
Confidence: high

### POL-13 · ADR resolved question is marked "not owner-verified" but sits in Resolved questions
Class: OPEN
Where: docs/policy/ADR.md:128
Claim: "*Answered (assistant default, 2026-10-31, not owner-verified):* a request names
a capability from perception (`perception.md#what-each-responsibility-must-report`)..."
Problem: `docs-conventions.md:493-496` says only an owner or study answer moves a
question to `## Resolved questions`; an assistant default stays in
`## Open questions` with that marker until the owner confirms. Here the marker is
present but the line is in `## Resolved questions`, and ADR 02 is treated as a
binding decision across the policy docs. A reader cannot tell whether ADR 02 is
owner-approved or an assistant proposal.
Evidence: opened `ADR.md:105-132` and `docs-conventions.md:461-506`; `rg` for
"assistant default" shows only this line in the policy docs.
Fix options: (A) move the line back to `## Open questions` until the owner
confirms; then move it with "(owner, <date>)". (B) if the owner did approve ADR 02,
change the marker to "(owner, 2026-10-31)" and keep it resolved. Recommendation: B
if the owner confirms; otherwise A. This is an owner answer, not a documentation
choice.
Confidence: high

### POL-14 · Perception calls the driving row "oracle-backed route and pose"; the route is a deterministic straight segment
Class: OPEN
Where: docs/policy/perception.md:235
Claim: "| Driving and approach | Oracle-backed route and pose | Local navigation, obstacle
response, approach, and mast clearance | Required | ... |"
Problem: `SiteNavigationWorkflow.navigate_to` builds
`Trajectory2D(points=(localization.position, target.position))`; the route is a
deterministic straight segment, not an oracle-backed route. The oracle-backed
inputs are the `SiteGeometry` (stay/no-go) and the scenario's approach pose.
Calling the route oracle-backed overstates the current baseline and hides that a
model-backed execution predictor must replace the deterministic segment.
Evidence: `authorization.py:222-236`; `scenarios/site_navigation.py:428-436`;
`DeterministicOracleSiteGeometryProvider` at `authorization.py:87-95`.
Fix options: (A) change the cell to "Deterministic straight-line route;
oracle-backed site geometry" and keep the model-backed column. (B) leave it and
add a note that the route is a fixed rule. Recommendation: A; it matches the code
and the fixed-rule baseline language in architecture.
Confidence: high

### POL-15 · File-trees generated filenames do not match the CLI
Class: BUG
Where: docs/policy/features/navigation/file-trees.md:43 (also cleaning/file-trees.md:50)
Claim: "`navigation-events.jsonl` ... `job-events.jsonl` and `job-summary.json`."
Problem: `site-navigation-demo` writes `site-navigation-events.jsonl`,
`site-navigation-job-events.jsonl`, and `site-navigation-summary.json`
(`cli/main.py:1028-1045`). The cleaning file-trees says `<scenario>.events.jsonl`,
but the invocations write `single-pane-events.jsonl` and
`genesis-single-pane-events.jsonl`, plus `single-pane-events.motion.json` /
`genesis-single-pane-events.motion.json` when motion evidence exists
(`cli/main.py:1014-1025`). A reader looking for the named files will not find
them, and the motion artifact is undocumented.
Evidence: opened `orchestration/cli/main.py:1014-1045`.
Fix:
```text
old (navigation):
- `navigation-events.jsonl` — the JSONL navigation event stream written by the
  `site-navigation-demo` invocation, by default under the configured output
  directory.
- `job-events.jsonl` and `job-summary.json` — the job record files the same
  scenario writes beside it.

new (navigation):
- `site-navigation-events.jsonl` — the JSONL navigation event stream written by
  the `site-navigation-demo` invocation, by default under the configured output
  directory.
- `site-navigation-job-events.jsonl` and `site-navigation-summary.json` — the
  job event stream and job summary the same scenario writes beside it.
- `site-navigation-motion.json` — the measured motion record, when the
  environment provides one.
```
```text
old (cleaning):
- `<scenario>.events.jsonl` — the JSONL event stream written by the
  `single-pane-demo` and `genesis-single-pane-demo` invocations, by default
  under the configured log directory.

new (cleaning):
- `single-pane-events.jsonl` and `genesis-single-pane-events.jsonl` — the JSONL
  event streams written by the `single-pane-demo` and `genesis-single-pane-demo`
  invocations, by default under the configured log directory.
- `single-pane-events.motion.json` and `genesis-single-pane-events.motion.json` —
  the measured motion record written beside the stream when the scenario provides
  one.
```
Confidence: high
