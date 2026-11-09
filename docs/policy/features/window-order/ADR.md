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

### 03. Job completion is the whole window, not the region set

**Decided:** the policy decides how a window is segregated into cleanable
regions — by terrain, reach, and the members in front of the glass. The
partition never changes what "complete" means: a window is complete when the
job specification's required panes are cleaned, and a region the policy leaves
best-effort is recorded, as the runoff strip is.

**Why:** the same window needs different regions on level ground and on a slope,
at different stand-offs, and around a sill or a hedge; that is a decision the
policy makes from its policy observation and its mechanism. Job completion is a
product rule, not a planning output, so it stays fixed.

**Rejected:** deriving job completion from the region set, which would let a
policy pass by defining small regions; a fixed region grid that cannot follow
terrain and reach.

**Consequence:** the required and best-effort split comes from
[the workable window face decision](../../architecture.md#the-workable-window-face-decision).
A window face whose required regions need a second working position is not
attempted at P0; it is skipped with `SECOND_POSITION_REQUIRED`, not partially
cleaned.

2026-11-01

### 04. The job counts windows

**Decided:** a window is the unit of the job — the job counts it, the window
order orders it, and job completion judges it. A window carries one or more
window faces, and the faces are ordered by the same rules that order windows.

**Why:** the glossary already calls a bay one window with its own roof, cheeks,
and glazing. Counting window faces as separate windows would compute three
independent positions for one projection and let the window order interleave
them with the rest of the house.

**Rejected:** a bay as three windows, which is what the pane-id prefix produces
today.

**Consequence:** the pane-id prefix no longer identifies a window. `window_id`
identifies the window, a `window_face_id` names the window face, and
`WindowTargetSet` is per window face with the window as the group of them. A
window order entry expands to its window faces' working positions.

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
