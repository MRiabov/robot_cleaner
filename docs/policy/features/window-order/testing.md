# Window order testing

The end-to-end and integration tests for window order. Unit tests live beside
the code.

## Integration

The integration tests drive the real `JobWorkflow`, its real event log, and the
`JobSummary` data model, and read the result back from the events. They live in
`tests/general/policy/features/window_order/test_job_workflow.py`.

### A window face workability skip is recorded and a deferred result is not

#### Setup

A job with four panes across two windows, distinct priorities, and distinct
travel and mast-reposition costs. One pane gets a `WindowFaceWorkability` `SKIP`
with `TIPPING_MARGIN_SHORT`, one gets `DEFERRED` with `MAP_STALE`, and two are
`WORKABLE`. A real `EventLog`.

#### Exercise

Apply the window face workability results, then select panes until no open pane
remains.

#### Verify

The skipped pane is `SKIPPED` with `TIPPING_MARGIN_SHORT`. The deferred pane is
not skipped; it stays `PENDING` and is not selected while the deferral's map
revision is current, then is assessed again when the revision changes. The
workable panes are selected in descending priority, then ascending travel cost,
then ascending mast-reposition cost, then pane identifier. Every selection emits
one `JOB_PANE_STATUS` event.

### Replaying the job events reproduces the same pane statuses and summary

#### Setup

A finished job whose event stream has been written to a JSONL file.

#### Exercise

Read the events back and rebuild the workflow from them.

#### Verify

Every pane status matches. The rebuilt summary equals the recorded summary field
for field, including the counts and the estimates.

### The job counts every window inside its scope and no window outside it

#### Setup

A job site with front windows, rear windows, and a neighbouring window, a
`FRONT_ELEVATION_ONLY` scope, and a second job with a `FRONT_AND_BACKYARD`
scope.

#### Exercise

Build each job definition and its queue.

#### Verify

The front-only job contains every front window inside the job site edge and no
rear or neighbour window. The front-and-backyard job contains the rear windows
as well. Each window count equals the number of `windows`, no separate count is
read, and a window outside the edge is absent from both.

### A discovered window joins the queue without preempting an authorized route

#### Setup

A P1 job in progress with an authorized route, and a window inside the scope
that becomes known after the job started.

#### Exercise

Add the window, then select panes until the route completes and the next pane is
chosen.

#### Verify

The window joins the queue once, is not selected ahead of the authorized route,
and is selected by the normal order once that route completes. A second policy
observation of the same window creates no duplicate.

### A refused pane is recorded, counted, and the job continues

#### Setup

A job whose second pane the runtime or the field technician refuses, with a
stable reason.

#### Exercise

Write the pane's status as `SKIPPED`, then select the next pane.

#### Verify

The refused pane keeps `SKIPPED`. The next open pane is selected. The window
that contains the refused pane reports `SKIPPED` rather than `COMPLETE`, and the
intervention count includes it.

## E2E

Planned. The end-to-end job test will live in
`tests/qualification/policy/test_multi_window_job.py` and will run a frozen
scene manifest through the real navigation, cleaning, and job features on the
simulator backend.

### A multi-window job reaches job completion with no routine human decision

#### Setup

A frozen scene manifest with at least two target windows and four cleanable
panes, a fixed seed, and the qualified robot revision.

#### Exercise

Run the job from the initial robot pose to its safe in-region terminal pose with
no human driving, target selection, or per-pane confirmation.

#### Verify

Every required pane reaches `COMPLETE`, no pane is falsely marked complete, the
summary reconciles with the counted job attempts, and the job record names the
outcome of every window.

#### Fail

A pane marked `COMPLETE` without a recorded pass fails the test, as does a human
decision that changed the outcome, and as does a job that stopped short of its
terminal pose.

### A window face with no feasible working position is skipped with its reason

#### Setup

A frozen scene manifest with one required window face whose ground, stance, or
reach leaves no feasible working position, a fixed seed, and the qualified robot
revision.

#### Exercise

Run the job through the window face workability predicate and the job workflow.

#### Verify

No pass is attempted on the window face. The pane is `SKIPPED` with the window
face workability reason, the job record keeps it required, and the job ends
unsolved rather than treating the skip as job completion
([window-order ADR 02](ADR.md#02-the-job-definition-carries-scene-intent-not-reachability)).

#### Fail

A skipped required pane that counts as complete fails the test, as does a pass
attempted from a position the predicate rejected.
