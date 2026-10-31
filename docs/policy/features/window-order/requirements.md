# Window order requirements

## Outcome

A job runs to a terminal job record that names the outcome of every pane and
every window in it. The robot cleans the reachable panes in a stable order,
keeps going after a skip, and leaves a stream that replays to the same statuses
and the same summary.

## Requirements

| ID | Requirement |
| --- | --- |
| [AUT-007](../../../prd.md#autonomy) | The job produces a cleaning order for the reachable windows and panes inside the operating domain. |
| [AUT-003](../../../prd.md#autonomy) | A representative job runs from start to a recorded job completion without routine human driving or per-pane confirmation. |
| [LOG-002](../../../prd.md#records-and-company-software) | The job record holds completed windows, skipped windows, faults, runtime, and estimated water and battery use. |
| [OPR-005](../../../prd.md#supervision) | A field technician can pause, resume, skip a pane, and switch to manual without ending the job. |
| [OPR-007](../../../prd.md#supervision) | A pane can be marked complete, skipped, blocked, manually cleaned, or needing a second pass. |

The job definition and its job record must hold:

1. Stable, unique job, window, and pane identifiers. A pane belongs to exactly
   one window, and every pane in the job is listed by its window.
2. One durable status per pane, from a closed set.
3. A stable order over the panes that are still open: priority first, then
   travel cost, then mast-reposition cost, then the pane identifier.
4. A second-pass pane that returns to the open set after the pending panes, so a
   first pass over the job is not interrupted, and without losing what the first
   pass recorded.
5. An append-only event per transition, carrying the job id, the pane id, the
   previous status, the new status, a stable reason, and the simulation time.
6. A summary that counts the statuses, the interventions, and the estimated
   runtime, water, and battery use.

Missing, stale, or contradictory pane identifiers never produce a silent repair.
The job definition is refused when the membership rules do not hold.

## Acceptance

### A job with unreachable panes skips them and continues

- Given a job whose definition marks two panes unreachable and four reachable.
- When the workflow starts and selects panes until none are left.
- Then the two unreachable panes are `SKIPPED` with `UNREACHABLE`, every
  reachable pane reaches `IN_PROGRESS` and then a durable outcome, and the
  summary counts two skipped and four completed panes rather than
dropping the unreachable ones.

### A refused pane is recorded and the job continues

- Given a pane the runtime refused to clean, with a stable reason.
- When the field technician or the policy records it as `SKIPPED`.
- Then the pane keeps that status, the next open pane is selected, and the
  intervention count rises by one.

### Replaying the events reproduces statuses and summary

- Given a finished job event stream.
- When the workflow rebuilds the job from that stream.
- Then every pane status matches the recorded one, and the summary is equal
  field for field.

### A pane claimed by two windows is refused

- Given a definition where one pane identifier appears in two windows.
- When the job definition is validated.
- Then creation fails and names the pane that is claimed twice. No pane is
  reassigned and no window is dropped.

### A second-pass pane follows the pending panes

- Given a pane marked `SECOND_PASS` while other panes are still pending.
- When the next pane is selected.
- Then the pane stays `SECOND_PASS` while any pane is still pending, is selected
  once none is, and its earlier pane cleaning result is still readable.

## Out of scope

- Driving to a pane, positioning, aligning, or cleaning it. Navigation and
  cleaning own those.
- Deciding whether a pane is reachable, unsafe, or clean enough. The job records
  the outcome that another feature or a person decided.
- Fleet scheduling, route planning between job sites, and quoting.
- The policy qualification result. A job record is an input to
  [evaluation](../../../evaluation/README.md), not a result of it.
