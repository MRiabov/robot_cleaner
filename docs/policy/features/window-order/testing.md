# Window order testing

The end-to-end and integration tests for window order. Unit tests live beside
the code.

## Integration

The integration tests drive the real `JobWorkflow`, its real event log, and the
`JobSummary` data model, and read the result back from the events. They live in
`tests/general/policy/features/window_order/test_job_workflow.py`.

### A reachable pane is sequenced in cost order and an unreachable pane is skipped

#### Setup

A job with four panes across two windows, one pane marked unreachable, distinct
priorities, and distinct travel and mast-reposition costs. A real `EventLog`.

#### Exercise

Start the workflow at simulation time `0`, then select panes until no open pane
remains.

#### Verify

The unreachable pane is `SKIPPED` with `UNREACHABLE`. The reachable panes are
selected in descending priority, then ascending travel cost, then ascending
mast-reposition cost, then pane identifier. Every selection emits one
`JOB_PANE_STATUS` event.

### Replaying the job events reproduces the same pane statuses and summary

#### Setup

A finished job whose event stream has been written to a JSONL file.

#### Exercise

Read the events back and rebuild the workflow from them.

#### Verify

Every pane status matches. The rebuilt summary equals the recorded summary field
for field, including the counts and the estimates.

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
