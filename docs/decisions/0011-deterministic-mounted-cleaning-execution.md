# 0011: Keep Mounted Cleaning Execution Deterministic

Status: Accepted
Date: 2026-07-18
Owner: Maksym Riabov
Related requirements: `ARM-010`, `AUT-004`, `AUT-005`, `CLN-005`
Related architecture: [Robotic policy architecture](../software/robot-policy/architecture.md), [robot runtime architecture](../software/robot-runtime/architecture.md), [AI/ML architecture](../software/ai-ml/architecture.md)
Related pull requests: [#172](https://github.com/MRiabov/robot_cleaner/pull/172)

## Context

The product requirements and paper describe autonomous pane targeting followed
by repeatable cleaning coverage. The paper specifically says that a large model
does not need to command every brush stroke and names a deterministic window-
cleaning system as a required component. M5 implements that interpretation with
a deterministic pane-local coverage plan and workflow.

Later policy-planning text nevertheless required a model to materially own an
alignment or cleaning-motion responsibility. The AI/ML architecture also
described direct VLA mast and cleaning action streaming as an ideal path. Those
statements made the mounted-cleaning execution boundary ambiguous and could
cause M19 to replace an inspectable, low-latency cleaning skill with a learned
trajectory generator merely to close a model-capability row.

The decision is required before M10 freezes provider ownership and M19 chooses
its action representation. It distinguishes model-derived understanding and
supervision from the actuator references that physically clean a pane.

## Decision Drivers

- Make repeatable pane coverage independent of model latency and availability.
- Keep every physical cleaning movement inspectable and reproducible.
- Preserve deterministic contact, force, workspace, water, and stability
  handling throughout mast operation.
- Allow models to add value where visual and semantic uncertainty exists.
- Preserve passive human supervision without routine alignment or per-pane
  confirmation.
- Match the deterministic cleaning system described in the paper and M5.

## Considered Options

### Option 1: Require Learned Cleaning Trajectories

A VLA or specialized learned policy would generate mast trajectories or
bounded action chunks for alignment, contact acquisition, and brush coverage.
Deterministic runtime authority would still reject unsafe output.

This could test end-to-end embodied action learning, but the available task has
a strong geometric solution, scarce specialized trajectory data, tight contact
and latency constraints, and a direct need for repeatability. Requiring learned
motion would also make model availability part of an otherwise local cleaning
servo path.

### Option 2: Deterministic Cleaning Executor With Model-Derived Evidence

Models may identify and ground panes, propose an alignment target and approach
vector, detect obstructions or anomalies, estimate visibility and completion,
and request stop, reobserve, skip, review, or one or two additional passes over
one bounded pane-local box. After deterministic authority accepts a pane target
and enters `MAST_OPERATION`, deterministic software generates and executes all
actuator references for alignment, approach, contact acquisition, coverage,
interruption response, back-off, and retraction. The same executor owns water
timing and measured progress.

Model output can materially change whether and where cleaning starts, whether
normal completion is interrupted, which valid box is recleaned, and whether it
receives one or two additional deterministic passes. It cannot stream or
persist the physical cleaning trajectory.

### Option 3: Human-Confirmed Cleaning Execution

An operator would confirm alignment and each pass while deterministic software
executes the movements. This reduces autonomous perception requirements, but it
violates the P0 passive-supervision contract and makes routine operation depend
on human decisions.

## Decision

Use Option 2 for P0 and the product architecture.

Once the runtime accepts a pane target and authorizes `MAST_OPERATION`, the
deterministic mounted-cleaning executor owns:

- conversion of the accepted target pose and approach vector into bounded yaw,
  elevation, and extension references;
- contact acquisition, maintenance, loss handling, force limiting, and bounded
  back-off;
- geometric coverage-path generation and measured progress reconciliation;
- water enablement and shutoff;
- pause, resume, abort, interruption, and bounded local recovery; and
- retraction to the declared safe mast state.

ML and other uncertain providers may propose pane geometry, target or approach
refinement, obstruction and accident evidence, contact or visibility evidence,
completion and gap estimates, and stop, reobserve, skip, review, or additional-
cleaning outcomes. A localized additional-cleaning request identifies the pane,
one axis-aligned box in the pane frame, the abnormal-soiling evidence,
confidence, source observation and belief revisions, validity horizon, a
`repeat_count` of one or two, and an optional bounded treatment intent such as
`extra_scrub_required` for localized adhered contamination such as bird
droppings. The box must lie wholly inside the current cleanable pane region and
cover no more than 25% of that region's area. It does not specify brush strokes,
actuator references, force, speed, or water timing. These remain revisioned
evidence or goals. A model provider must not
emit mast trajectories or action chunks for mounted cleaning, and model loss or
timeout must not leave persistent mast motion or water flow.

An accepted additional-cleaning request may interrupt normal completion. The
deterministic interrupt arbiter applies it at a safe motion checkpoint, rejects
an out-of-bounds, non-finite, degenerate, stale, or over-25% box, and generates
the localized coverage path inside the accepted box. Only one additional-
cleaning box may be active at a time. Duplicate or overlapping requests are
coalesced without adding their repetition counts, and one box or overlapping
dirty region may receive at most two additional passes for the pane attempt.
For `extra_scrub_required`, the executor selects the versioned deterministic
extra-scrub pattern and owns its speed, overlap, internal scrub cycles,
contact/force envelope, and water timing. Configured pass, region, simulation-
time, water, battery, and recovery budgets prevent unbounded cleaning. An
unresolved request after budget exhaustion becomes a visible review or
autonomous-incomplete outcome rather than silently extending actuation.

The deterministic executor advances from measured state and simple local
confirmations, not from command acceptance alone. Runtime safety and firmware
remain independently authoritative. Routine human alignment and per-pane
completion confirmation remain outside nominal P0 operation.

M5 review visualization follows the same distinction. Target-pane soiling is
partitioned into visual-only, non-colliding spatial cells. A cell consumes at
most one treatment pass from each successfully confirmed planned glass stroke
whose swept `350 mm` brush footprint intersects it; frame strokes, failed or
unconfirmed motion, the wrong pane, and untouched or unreachable glass consume
nothing. Film cells remain visible until `1 + extra_pass_count` distinct normal
coverage strokes have crossed them. Irregular adhered-spot cells ignore normal
coverage entirely and consume one pass only after a complete confirmed
localized scrub cycle; all internal strokes in that cycle share one treatment
pass identity, so waypoint or pattern subdivision cannot impersonate repeated
scrubbing. This is deterministic execution-coupled review evidence, not
simulated fluid/dirt physics or a claim of real cleaning quality.

For ordinary rectangular windows, the versioned deterministic normal-cleaning
pattern is window-level and top-first. The cleanable denominator is the union
of the window's glass panels; exterior frames and sills are not coverage. The
executor first performs four to six reciprocating full-width strokes (default
five) along the top of the whole window so water reaches the assembly quickly.
It then completes window-wide upper, middle, and lower horizontal cleaning
boxes in that order. Each box uses a continuous N-like path: an approximately
vertical coverage stroke, an angled lateral advance nominally around `30°`, the
opposite vertical stroke, and the next angled advance. The angle and spacing
close brush-footprint gaps rather than serving as exact pose targets. The upper
box uses approximately `0.25 m` strokes; the middle and lower boxes use broader
physical `0.50-0.75 m` strokes. An individual panel top may receive one or two
extra strokes, but never becomes a separate repeated panel-cleaning phase. This
top weighting represents the ordinary prior that upper glass accumulates more
dirt; revisioned dirt-severity evidence may increase bounded treatment without
granting trajectory authority to a model.

Each box's N-column set also includes the brush-safe left and right edge anchors
of every pane it intersects. This makes the swept brush footprint reach the
pane-box corners before progressing across the next internal member without
turning the window-wide boxes into per-pane repetitions. Reconstructed geometry
may make those corner targets approximate; uncertainty inflation, measured
contact, and clearance remain authoritative over the geometric preference.

Internal glazing bars or mullions may be traversed in contact only when the
compliant-brush envelope and measured contact force, clearance, and snag checks
authorize traversal. If they do not, the executor preserves the window-level
coverage intent by disabling water, backing off from the surface, moving
through a collision-checked transition, reacquiring contact, and reauthorizing
water on the other side. If reach limits exclude only a contiguous bottom
region, the executor may finish without that region only after measured
executed coverage reaches at least `80%` of total cleanable glass area and all
required upper work is confirmed.
Any unreachable top/interior gap or result below `80%` routes to deterministic
reposition, review or autonomous-incomplete; planned coverage and a completed-
stroke counter cannot authorize completion.

This boundary does not prohibit model-backed chassis navigation or local
obstacle response before mast operation. The minimum model-backed P0 slice may
satisfy fast embodied action ownership through those mobility
responsibilities. Cleaning-related model capability is evaluated through target,
anomaly, visibility, contact, and completion evidence and its downstream effect
on the deterministic executor.

## Consequences

### Positive

- M5 becomes the permanent cleaning execution boundary rather than a temporary
  oracle baseline to be replaced by M19.
- Cleaning remains local, bounded, reproducible, and available if a model
  worker is delayed or unavailable.
- M19 can measure genuine model value without requiring a learned solution for
  a well-defined geometric control problem.
- Model and deterministic ownership can be attributed separately in traces and
  ablations.

### Negative Or Cost

- The deterministic executor must handle pane geometry variants, contact
  transitions, interruption, and measured-progress reconciliation explicitly.
- Models cannot claim cleaning-motion ownership merely by outputting or
  approving a trajectory.
- A later learned cleaning controller would require this decision to be
  revisited rather than entering as an implementation detail.

### Follow-Up Work

- Keep M10 proposal contracts capable of distinguishing model-derived evidence
  and goals from deterministic mounted-cleaning trajectories.
- Make M11 `REF-1` exercise the executor across normal and interrupted panes.
- Replace M19's learned cleaning-motion gate with model-backed navigation and
  mounted-cleaning supervision evidence.
- Record planned coverage, measured executed coverage, and visual completion as
  distinct evidence sources.
- Replace M5's pane-only uniform vertical passes with the window-level
  full-width top strokes and ordered upper/middle/lower N-zigzag boxes,
  including at most two optional panel-top strokes, contact-safe internal-
  member handling, and the bottom-only `80%` reach rule.
- Add the pane-local box request with a 25% area ceiling and one-or-two repeat
  count, plus deterministic localized-coverage planning, single-active-request
  arbitration, duplicate coalescing, and retry/resource budgets.
- Make M8 generate seeded, visibly distinct ordinary and abnormal-soiling pane
  appearances across multiple severity bands, including localized adhered
  contamination, with pane-local evaluator truth; make M9 preserve the pixels
  while physically separating severity/box/treatment labels and recording the
  proposal-through-execution trace used by M17, M19 and evaluation.

## Validation And Revisit Trigger

Validate the decision with fixed normal and faulted M5/M11 episodes that use
measured Genesis mast and compliant-brush state, never direct endpoint
assignment. The executor must meet coverage, contact, water, pause, abort,
freshness, force, and safe-retraction gates without a model generating physical
cleaning motion. Normal-pattern evidence must show four to six full-width top
strokes followed by complete window-wide upper, middle, and lower N-zigzag
boxes, approximately `0.25 m` upper strokes, physical `0.50-0.75 m`
middle/lower strokes, no more than two optional strokes at any individual panel
top, safe internal-member traversal or dry backed-off transitions, and either
complete glass coverage or a bottom-only omission with at least `80%` measured
coverage. Fixed abnormal-soiling evidence must also request valid and
invalid pane-local boxes, one and two repeats, and extra scrubbing; each accepted
request must interrupt at a safe checkpoint, cover no more than 25% of the
cleanable pane, produce a deterministic localized path, and terminate after at
most two additional passes within the declared resource budgets.

Revisit only if measured held-out evidence shows that deterministic target-to-
trajectory conversion cannot achieve the required coverage or contact behavior
inside the declared pane geometry and actuator envelope, and a learned
controller demonstrates a material improvement with acceptable latency,
reliability, data provenance, failure behavior, and deterministic safety
authority. Such a change requires a new decision record and matching product,
plan, architecture, evaluation, and paper updates before qualification.
