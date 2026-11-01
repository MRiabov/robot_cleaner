# Window order data models

## Models

### `CleaningJob`

One cleaning assignment: the job identifier, the windows, and every pane it
contains. It is fixed before the job starts and is never edited during one.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `job_id` | text, non-empty | Stable job identifier, unique in the run |
| `windows` | ordered `JobWindow` list | The windows in the job |
| `panes` | ordered `JobPane` list | Every pane the job contains |

The producer rejects a definition whose pane identifiers repeat, whose window
identifiers repeat, whose window lists a pane that is absent, whose panes are
not all listed by a window, or whose pane appears in two windows. It also
rejects a pane whose `window_id` differs from the window that lists it.

### `JobWindow`

A stable window identity and its panes: `window_id`, and `pane_ids` as an
ordered list of pane identifiers.

### `JobPane`

One pane as the job plans it, with the estimates the summary sums.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `pane_id` | text, non-empty | Stable pane identifier, unique in the job |
| `window_id` | text, non-empty | The window that contains it |
| `reachable` | boolean | False marks the pane skipped when the job starts |
| `priority` | integer, default `0` | Higher wins the ordering |
| `travel_cost_m` | metres, `>= 0` | Estimated travel to the pane |
| `mast_reposition_cost` | dimensionless, `>= 0` | Estimated mast repositioning |
| `estimated_execution_s` | seconds, `>= 0` | Estimated cleaning time |
| `estimated_water_l` | litres, `>= 0` | Estimated water for the pane |
| `estimated_battery_wh` | watt-hours, `>= 0` | Estimated energy for the pane |

### `JobSummary`

The machine-readable account of a job at any point, written by `JobWorkflow` as
`job-summary.json`.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `job_id` | text | The job it summarises |
| `pane_statuses` | pane id to status | Every pane and its current status |
| `window_statuses` | window id to status | One status per window |
| `completed_panes` | count | Panes in `COMPLETE` |
| `skipped_panes` | count | Panes in `SKIPPED` |
| `failed_panes` | count | Panes in `FAILED` |
| `paused_progress` | pane id to [`PausedPaneProgress`](../cleaning/data-models.md), default empty | The partial progress of a paused pane, written at the pause and cleared when the pane reaches a result |
| `second_pass_panes` | count | Panes in `SECOND_PASS` |
| `intervention_count` | count | Skipped, failed, and manually cleaned panes together |
| `estimated_runtime_s` | seconds | Sum over panes in `COMPLETE` and `MANUAL_CLEANED` |
| `estimated_water_l` | litres | Sum over the same panes |
| `estimated_battery_wh` | watt-hours | Sum over the same panes |

## Enums

### `PaneJobStatus`

| Value | Meaning |
| --- | --- |
| `PENDING` | In the job, not started |
| `IN_PROGRESS` | Selected and being worked |
| `COMPLETE` | Cleaned and recorded |
| `SECOND_PASS` | Wants one more pass |
| `SKIPPED` | Intentionally not cleaned, with a reason |
| `MANUAL_CLEANED` | Cleaned by the field technician |
| `FAILED` | Attempted and not cleaned, with a reason |

Owned by `src/robot_cleaner/policy/features/window_order/models.py`.

## Invariants

1. A job definition is complete and one-to-one: every pane belongs to exactly
   one window, and every window lists only panes that belong to it.
2. A pane result must be a durable status. `PENDING` and `IN_PROGRESS` are never
   recorded as results.
3. A result is accepted only for the pane currently in `IN_PROGRESS`.
4. The next pane is chosen from `PENDING` and `SECOND_PASS` panes, pending panes
   first, then by descending priority, then travel cost, then mast-reposition
   cost, then pane identifier.
5. A window status is derived from its panes by the first rule that matches, in
   this order: any pane `IN_PROGRESS` gives `IN_PROGRESS`; any pane
   `SECOND_PASS` gives `SECOND_PASS`; any pane `PENDING` gives `PENDING`; any
   pane `FAILED` gives `FAILED`; any pane `SKIPPED` gives `SKIPPED`; any pane
   `MANUAL_CLEANED` gives `MANUAL_CLEANED`; otherwise the window is `COMPLETE`.
6. Every transition appends one event with the job id, pane id, previous status,
   new status, reason, and simulation time. Event time never moves backwards.
7. The estimates are summed over `COMPLETE` and `MANUAL_CLEANED` panes only, so
   a skipped or failed pane does not claim the time or water it never used.
8. A job is started once. Starting a second time is refused.
