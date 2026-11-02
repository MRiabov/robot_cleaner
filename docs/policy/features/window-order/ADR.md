# Window order decisions

Numbered decisions owned by the window-order feature. The entry format is in
[the docs conventions](../../../docs-conventions.md#decisions).

### 01. The window order is a stable cost ordering over an append-only job record

**Decided:** the next pane is the open pane with the highest priority, then the
lowest travel cost, then the lowest mast-reposition cost, then the lowest pane
identifier. `PENDING` panes come before `SECOND_PASS` panes, so a first pass
over the job is never interrupted by a repeat. Every transition appends one
event with its simulation time, and the pane statuses and the summary are
rebuilt from those events rather than from memory.

**Why:** the order is inspectable and repeatable, so two runs of the same job
can be compared, and an episode replay reproduces the pane statuses exactly.
Deferring second passes keeps the job's travel and setup cost in one sweep.

**Rejected:** a queue that is popped in arrival order, which makes the job
dependent on when a result happened to arrive; re-planning the whole order after
every pane, which changes the sequence for no measured gain.

2026-10-30

### 02. The job definition carries scene intent, not reachability

**Decided:** a job definition carries the scene's window pane class and whether
the pane is required. It carries no reachability flag. The policy reports
`WindowFaceWorkability` for a `CLEANABLE` pane, and the workflow records a
`SKIP` as a `SKIPPED` transition with the window face workability reason. A
`DEFERRED` result triggers a re-observation, not a skip. A `MANUAL` or
`NON_TARGET` pane is recorded from the job specification and is never a policy
skip.

**Why:** reachability is a function of the estimated map, the stance, the
mechanism, and the pass, so the job definition cannot know it before the policy
has looked. A flag either duplicates the policy's answer or lets the policy
write its own count, and the earlier `reachable` field marked a pane skipped
before the run for a reason the run never checked.

**Rejected:** a `reachable` boolean on `JobPane`; marking a pane skipped at job
start from a pre-run flag; letting a policy skip turn a required pane into an
expected-manual one.

**Consequence:** `JobPane.reachable` is removed; the skip reason is the window
face workability reason; and the job summary keeps a scene-declared manual pane
distinct from a policy skip.

2026-11-02

## Open questions

- The order is stable over an append-only job record
  ([01](#01-the-window-order-is-a-stable-cost-ordering-over-an-append-only-job-record)).
  When a skip changes the cost of what is left, does the order stay stable or is
  it recomputed?
- Does the order cost include each window's station plan and the support cycle
  between stations, or only the approach pose? A wide window's several stations
  can cost more than a nearer window's one, so the answer changes
  [01](#01-the-window-order-is-a-stable-cost-ordering-over-an-append-only-job-record)'s
  cost.
