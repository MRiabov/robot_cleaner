# Window order requirements

## Outcome

A job runs to a terminal job record that names the outcome of every pane and
every window in it. The robot cleans the workable panes in a stable order, keeps
going after a skip, and leaves a stream that replays to the same statuses and
the same summary.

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
2. The scene's window pane class — `CLEANABLE`, `MANUAL`, or `NON_TARGET` — and
   whether the pane is required. The definition carries no reachability flag;
   the policy's window face workability result is an outcome, not an input.
3. One durable status per pane, from a closed set.
4. A stable order over the panes that are still open: priority first, then
   travel cost, then mast-reposition cost, then the pane identifier. A pane
   deferred on the current map revision is not in the open set.
5. A second-pass pane that returns to the open set after the pending panes, so a
   first pass over the job is not interrupted, and without losing what the first
   pass recorded.
6. An append-only event per transition, carrying the job id, the pane id, the
   previous status, the new status, a stable reason, and the simulation time.
7. A summary that counts the statuses, the interventions, and the estimated
   runtime, water, and battery use, and keeps a scene-declared manual pane
   distinct from a pane the policy skipped.

Missing, stale, or contradictory pane identifiers never produce a silent repair.
The job definition is refused when the membership rules do not hold.

## Acceptance

### A job with panes the policy cannot work skips them and continues

- Given a job of six required panes, and a policy that reports two window faces
  with no feasible working position.
- When the workflow records the window face workability results and selects
  panes until none are left.
- Then the two panes are `SKIPPED` with the reason each window face workability
  result carries, every workable pane reaches `IN_PROGRESS` and then a durable
  outcome, and the summary counts two skipped and four completed panes rather
  than dropping the skipped ones.

### A scene-declared manual pane is not a policy skip

- Given a job definition with one pane declared `MANUAL` and one required pane
  the policy skips with `STANCE_UNSUPPORTED`.
- When the job record is written.
- Then the manual pane is recorded from the job specification and the skipped
  pane carries the policy's reason, the two are counted separately, and the
  manual pane does not make the required pane's skip complete.

### The workable window face decision agrees with the owner

- Given a fixed set of generated scenes covering ordinary windows, uneven or
  soft ground, obstructed stances, projecting sills, and a window face that
  needs a second position.
- When the policy assesses every target window face and the owner reviews the
  compiled scene.
- Then every window face the owner judges cleanable is `WORKABLE` with a
  position the executor can use, every window face the owner judges not
  cleanable is `SKIP` with the matching reason, and a window face the owner
  judges cleanable that the policy skips is a predicate failure rather than a
  valid skip.
- The review records the accepted and rejected window faces, their reasons, and
  their positions before the predicate revision is frozen.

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
- Deciding whether a window face is workable. The policy's window face
  workability predicate owns that decision; the job records the outcome it
  reports.
- Deciding whether a pane is clean enough. The job records the outcome that
  another feature or a person decided.
- Fleet scheduling, route planning between job sites, and quoting.
- The policy qualification result. A job record is an input to
  [evaluation](../../../evaluation/README.md), not a result of it.
