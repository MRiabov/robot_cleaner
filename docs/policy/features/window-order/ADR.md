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
