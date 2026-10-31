# Window order file trees

## Owned

- `src/robot_cleaner/policy/features/window_order/models.py` — `CleaningJob`,
  `JobWindow`, `JobPane`, `PaneJobStatus`, `JobSummary`.
- `src/robot_cleaner/policy/features/window_order/sequencing.py` —
  `JobWorkflow`.
- `src/robot_cleaner/orchestration/cli/main.py` — the `job-demo` CLI invocation
  that writes the event stream and the summary.
- `tests/general/policy/features/window_order/test_job_workflow.py`.

## Documents

- `README.md` — the feature and its reading path.
- `requirements.md` — the outcome, requirements, acceptance, and scope.
- `data-models.md` — the job definition, the status, and the summary.
- `ADR.md` — the ordering decision.
- `testing.md` — the integration tests and the planned end-to-end job test.
- `file-trees.md` — this file.

## Shared

- `src/robot_cleaner/runtime/models.py` — `RuntimeEvent`, `EventName`,
  `EventValue`, and `EventLog`, the writer of the job event stream; published by
  the runtime epic.
- The job specification produced with the scene, which supplies the pane and
  window identities the caller maps into `CleaningJob`.

## Generated

- `job-events.jsonl` — the append-only job event stream written by `job-demo`,
  one runtime event per transition, by default under the configured log
  directory.
- `job-summary.json` — the `JobSummary` data model written by the same
  invocation.

Neither is committed. Both are reproduced by the invocation from the job
definition, and the event stream is the input to episode replay.
