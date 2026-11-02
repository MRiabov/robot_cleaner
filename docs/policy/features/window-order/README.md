# Window order

## What this is

The job definition, the status of every pane and window in it, the order the
windows are cleaned in, and the job record a finished job leaves. It answers
which pane is next, what happened to the pane before, and whether the job is
done.

Three properties define it. The job definition is fixed before the job starts,
and a pane belongs to exactly one face of exactly one window. The order is a
stable cost ordering over the panes that are still open, so the same job with
the same costs always yields the same sequence. Every transition is appended to
the job event stream with its simulation time, so the pane statuses and the
summary can be rebuilt from the events alone.

A skip does not end the job. An unreachable pane is marked skipped when the job
starts, an unsafe pane is marked skipped when the attempt reaches it, and either
way the remaining panes continue. `SKIPPED`, `MANUAL_CLEANED`, and `FAILED` stay
distinct, because they mean different things to the property owner and to the
counted job attempts.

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
- The pane identifiers and window membership that the scene's job specification
  defines, mapped into `CleaningJob` by the caller.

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
