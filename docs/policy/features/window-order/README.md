# Window order

## What this is

The job definition, the status of every pane and window in it, the order the
windows are cleaned in, and the job record a finished job leaves. It answers
which pane is next, what happened to the pane before, and whether the job is
done.

Four properties define it. The job names its scope — front elevation only, or
the front and rear elevations — and the robot counts every window inside the
scope and the job site edge; it is not handed a separate window count. At P0 the
scope and counted windows are fixed before the job starts. At P1 a window
discovered after the job starts joins the queue once and does not preempt an
authorized route. A pane belongs to exactly one window face of exactly one
window. The order is a stable cost ordering over the panes that are still open,
so the same job with the same costs always yields the same sequence. Every
transition is appended to the job event stream with its simulation time, so the
pane statuses and the summary can be rebuilt from the events alone.

A skip does not end the job. A pane the policy finds no workable window face for
is marked skipped when the policy reports it, a pane the runtime refuses is
marked skipped when the attempt reaches it, and a scene-declared manual or
out-of-scope pane is recorded from the job specification. The remaining panes
continue. `SKIPPED`, `MANUAL_CLEANED`, and `FAILED` stay distinct, because they
mean different things to the property owner and to the counted job attempts, and
a scene-declared manual pane is not a policy skip.

The job definition carries scene intent, not reachability. The policy decides
whether a window face is workable from the estimated map and reports the result;
the job order records it and never reads a pre-run reachability flag
([window-order ADR 02](ADR.md#02-the-job-definition-carries-scene-intent-not-reachability)).

## Read next

- [requirements](requirements.md)
- [data-models](data-models.md)
- [ADR](ADR.md)
- [testing](testing.md)
- [Manual verification](manual-verification.md)
- [file-trees](file-trees.md)
- [policy architecture](../../architecture.md) for how the job fits the closed
  loop

## Consumes

- `RuntimeEvent`, `EventName`, `EventValue`, and `EventLog` from
  `src/robot_cleaner/runtime/models.py`, owned by the runtime epic. The runtime
  event is the append-only log this feature reads back, and `EventLog` writes
  it.
- The job scope, the pane identifiers, window membership, window pane class,
  and required flag that the scene's job specification defines, mapped into
  `CleaningJob` by the caller.
- The `WindowFaceWorkability` result the policy reports for a `CLEANABLE` pane,
  and its reason. Window order records a `SKIP` as a `SKIPPED` transition; it
  never decides window face workability itself.

## Owns

- `src/robot_cleaner/policy/features/window_order/models.py` — the job
  definition, pane and window entities, pane status, and the job summary.
- `src/robot_cleaner/policy/features/window_order/sequencing.py` —
  `JobWorkflow`: start, next-pane selection, result recording, episode replay,
  and the summary.
- The job event stream and summary that `JobWorkflow` writes when a case runs
  it.
- The integration tests in
  `tests/general/policy/features/window_order/test_job_workflow.py`.
