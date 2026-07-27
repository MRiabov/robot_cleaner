# Agent Task: Autonomous Window Cleaning

Status: Deterministic policy implemented; final Genesis mast/brush execution acceptance suspended
Owner: Maksym Riabov
Branch: `feature/p0-single-pane-cleaning`
Base: `feature/p0-stability-policy` at `2252a13`; M5 consumes M4's committed gate

## Outcome

An autonomous policy can use exact scenario geometry to align to, clean, and
retract from one rectangular multi-panel window with a deterministic top-first
coverage plan.
It produces a replayable path result, keeps water enabled only for active
cleaning, and reaches a defined safe outcome for pause, abort, E-stop, and
injected cleaning faults.

## Authoritative Normal Path Reference

![Annotated whole-window cleaning path, predating generic region coverage](../../images/m5-window-cleaning-path-reference.png)

The annotated reference above owns the spatial intent of the normal path. It
predates generic coverage and still draws exactly three glass bands, no
frame-region sweep, and a single-panel window; the numbered description below is
authoritative wherever the two disagree, and the drawing is due for
regeneration.

1. Apply four to six full side-to-side reciprocating passes (default five) over
   the top frame ledge assembly, including the tops of internal frame members,
   to dislodge the dirtier top-edge deposits and wet the assembly quickly.
2. Sweep every remaining non-glass cleanable region -- side stiles, reveals, and
   the lintel -- before touching glass, so grit dislodged from a member cannot
   fall onto glass already cleaned beneath it. Regions come from measured
   geometry, not member names, and each is swept along its own long axis by the
   same zigzag primitive at a depth resolved from how far it stands proud of the
   glass plane.
3. Complete one window-wide first band with a continuous N-like zigzag using
   approximately `0.25 m` strokes.
4. Complete the remaining window-wide bands with the same N-like zigzag using
   broader `0.50-0.75 m` strokes, working top-down and alternating direction,
   subject to the bottom-only `80%` reach rule.

The band count follows reachable height rather than a fixed stage list: a window
that fits in three bands reproduces the historical upper/middle/lower shape, and
a taller one simply emits further bands beneath them. Likewise the panel count is
free -- a two-panel window and an irregular nine-panel one use the same code
path, because bands are window-wide and the column set is derived per intersected
panel.

One N unit is a near-vertical coverage stroke, an angled lateral advance
(nominally around `30°`, adjusted to close coverage gaps), the opposite vertical
stroke, and the next angled advance. The boxes divide the whole window rather
than each panel. An individual panel top may receive one or two extra strokes,
but it must not become a separately repeated panel-cleaning phase. The drawing
expresses coverage order; measured contact, force, clearance, snag, stability,
and reach gates remain authoritative for every physical segment.

The first phase targets only the top frame ledges rather than counted glass
coverage. The frame-region sweep in step 2 is what covers the remaining
non-glass surfaces; neither phase earns glass coverage credit. The frame pass uses an
explicit window-local top-frame contact line derived from the selected M8 top
rail geometry. For the current `120 mm` brush and exact M8 frame, that line is
biased below the rail's upper edge so the uncertainty-inflated brush envelope
does not collide with the facade or lintel; it must still remain above the
glass top, so the visual pass rides on the top rail rather than inside the
pane. Within each glass box, the deterministic column set includes the
brush-safe left and right edge anchors of every intersected pane. A `350 mm`
brush therefore places its centre half a brush width inside a pane edge (or at
one clamped centre for a pane no wider than the brush), sweeps the pane-box
corners, and only then advances across the next internal member. These anchors
are best estimates when perception is imperfect, not permission to override
uncertainty-inflated clearance or measured contact limits.

Genesis execution carries the planned stroke contact region into mounted
clearance authorization. During the first top-frame phase the selected region is
the full frame assembly, allowing the predictive gate to accept contact with the
named top-frame, side-frame, and internal-member geometry when measured force,
snag, mast, and base checks remain safe. During the upper, middle, and lower
glass boxes the selected region is the individual pane id, so the same frame and
mullion geometry remains an obstacle and the workflow must use a water-off
backed-off transition before entering the next pane span.

## Source Requirements

- Product requirement: [Story 5: Autonomous Pane Cleaning](../../product/prd.md#story-5-autonomous-pane-cleaning), [Story 6: Water Supply Flexibility](../../product/prd.md#story-6-water-supply-flexibility), and [P0 safety requirements](../../product/prd.md#112-safety-and-stability).
- Implementation milestone: [Milestone 5](../../software/implementation-plan.md#milestone-5-autonomous-pane-cleaning).
- Owning architecture: [runtime state and mode separation](../../software/robot-runtime/architecture.md#31-state-model), [runtime authority](../../software/robot-runtime/architecture.md#34-command-and-safety-authority), [alignment](../../software/implementation-plan.md#63-alignment), [cleaning](../../software/implementation-plan.md#64-cleaning), and [simulation runtime integration](../../software/simulation/architecture.md#7-runtime-integration).
- Related decisions: [Decision 0001](../../decisions/0001-genesis-robot-description-format.md).

## Dependencies

- M2 runtime command authority and water interlocks are present on `origin/main`.
- M3 simulator-neutral Genesis adapter is present on `origin/main`.
- Reopened [`M3-R1`](./p0-genesis-robot-mobility.md) must visually accept the
  complete robot, qualify direct time-progressive stabilizer/yaw/elevation/
  extension motion, qualify the low-resolution compliant brush, and bind those
  mechanisms through `R5` before this task can claim final Genesis execution.
- M4's authoritative stability-gate contract is available at `2252a13` and is this branch's direct base. Merge M4 before M5.

## In Scope

- Typed window-local rectangular panel/member geometry, bounded mast target
  poses, and stable window/panel/frame identifiers.
- Oracle geometry, cleaning-start pose, retraction pose, and deterministic pane-local to mast-target mapping.
- Four-to-six reciprocating passes over the top frame ledges followed by ordered
  window-wide upper, middle, and lower N-zigzag boxes; approximately `0.25 m` upper
  strokes; `0.50-0.75 m` middle/lower strokes; no more than two optional strokes
  at an individual panel top; overlap, internal-member traversal validation,
  and glass-only coverage calculation.
- A pane-cleaning state machine using simulator-neutral runtime commands and an injected M4 safety-gate protocol.
- Water, pause/resume/abort, contact-loss, over-threshold force-transient,
  low-water, actuator-limit, and E-stop behavior with structured events.
- Fixed-seed single-pane fake and Genesis scenario assets, executable demonstration, and deterministic tests.

## Out Of Scope

- Stability, wind, load, support-polygon, or uncertainty calculation. M4 owns all production safe-to-clean decisions.
- Production perception, learned dirt estimation, model providers, multi-window
  job sequencing, navigation, detailed cleaning-fluid/dirt physics, physical
  firmware, and HIL.
- Claims about real-world cleaning quality or sim-to-real validation.

## Contracts And Invariants

- Pane-local coordinates use metres with origin at the pane's lower-left corner; `+x` points right and `+y` points upward when viewing the exterior pane face.
- Oracle providers use stable pane/frame identifiers and bounded `MastTargetPose` values; they do not expose Genesis APIs or raw actuator effort.
- The planner finishes all top-frame passes and the complete window-wide
  upper box before the middle box, then finishes the complete middle box before
  the lower box. Within each box, alternating approximately vertical strokes
  and angled lateral advances form a continuous N-like path. Internal glazing
  members are crossed in contact only when compliant-brush force, clearance,
  and snag checks authorize it; otherwise the crossing requires water-off,
  backoff, non-contact transit, contact reacquisition, and water
  reauthorization.
- Glass panels alone form the coverage denominator. Only an unreachable bottom
  strip may be omitted, and only while confirmed execution covers at least
  `80%` of total glass area.
- A window may be cleaned from more than one parking position. Where a single
  standoff cannot authorize every row -- the boom must cross a protruding sill,
  and how low it crosses depends on where the boom starts -- the machine
  retracts, stows, drives, redeploys, and resumes. The mast never moves while
  the base does. Coverage is judged over the union of setups against the same
  `80%` bar; the bar is not lowered because one setup fell short.
- Repositioning is expected but not free, and a single setup is preferred. Each
  reposition costs a retract/stow/drive/deploy/settle cycle and restarts base
  drift accounting, so take a second setup when geometry requires it, not to
  recover from tuning.
- At most two setups per window, three at the outside. Mast compaction dominates
  the cost and a job spans many windows, so the count multiplies across the site.
  A window needing a fourth position is reported as a tool or geometry limit
  rather than covered by a longer sequence.
- Every mast movement and water-enable transition consumes M4's current `StabilityAssessment`; M5 does not derive stability from its own inputs.
- M4's missing, stale, future-dated, uncertain, denied, or out-of-envelope result fails closed: water is disabled and the workflow pauses before another cleaning command.
- Water may be enabled only while runtime workflow state is `CLEANING`, physical mode is `MAST_OPERATION`, the safety decision is current, and water state is available.
- Pause, abort, and E-stop immediately request the runtime safe halt, disabling water. Resume returns through an explicit runtime transition and reauthorizes before water may be enabled again.
- Contact loss and low water pause for intervention; an over-threshold force
  transient and an actuator limit enter runtime fault lockout. Every outcome is
  evented using simulation time.

## Acceptance Scenarios

### Scenario: Deterministic top-first window completion

- Given: a fixed-seed oracle window with two glass panels and a physical
  mullion, current safety inputs, and an M4-compatible gate.
- When: the workflow executes five reciprocating passes over the top frame ledges, then
  complete window-wide upper, middle, and lower N-zigzag boxes in order.
- Then: approximately `0.25 m` upper strokes and `0.50-0.75 m` middle/lower
  strokes close brush-footprint gaps; no panel top receives more than two
  optional extra strokes; each internal-member crossing is either explicitly
  force/clearance/snag-authorized or dry and backed off; confirmed glass
  coverage is at least `80%`; water is off at completion; and the event stream
  is repeatable.
- And: the accepted Genesis run moves mast yaw, elevation, and extension through
  the bounded multi-step M3 controller and visibly compresses/releases the M3
  compliant brush in recorded `soft_contact` mode; direct joint endpoint
  assignment or a rigid/visual-only brush is not final cleaning-execution
  evidence.

### Scenario: Unsafe or stale cleaning authorization

- Given: the workflow is aligned or cleaning.
- When: M4 returns a denied, stale, future-dated, or out-of-envelope `safe_to_clean` decision.
- Then: no further mast command reaches the adapter, water is disabled, the workflow pauses, and its structured event names the supplied reason code.

### Scenario: Injected cleaning fault

- Given: water is enabled during a cleaning pass.
- When: the scenario injects contact loss, an over-threshold force transient,
  low water, actuator limit, pause, abort, or E-stop.
- Then: the specified pause, fault-lockout, manual-recovery, or E-stop outcome occurs; water is disabled; and the deterministic event stream identifies the fault and simulation timestamp.

## Required Verification

```bash
just check
```

Additional verification:

```bash
PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner genesis-single-pane-demo --seed 17 --events-path /tmp/single-pane-events.jsonl
just render-dispatch render-m5-residential-cleaning \
  artifacts/milestone-5/residential-cleaning-review \
  '701 dublin-zero-setback-bay house.window.front.left.pane artifacts/milestone-5/residential-cleaning-review' \
  remote
```

The original Genesis scenario mounts the standalone static pane asset and calls
M4's real evaluator for every cleaning-stage authorization. Its repaired
adapter now uses bounded controller motion and the compliant brush, but the
standalone pane does not represent current M8 window geometry and produces no
reviewable video. The residential render command instead resolves both
cleanable panels and the reachable members of an exact M8 window plus its
facade context, records the full-physics runtime episode,
and retains a failed episode with `NOT_ACCEPTABLE` status rather than dropping
or relabelling it.

## Demonstration Or Evaluation Artifacts

The executable demonstration writes a JSONL event stream. The residential
review additionally writes an MP4 and manifest binding the M8 generator and
scene digest, window/panel semantic IDs and exact geometry digest, robot/controller and
brush revisions, clearance-parameter revision, camera, video hash, and measured result. The first such run on
2026-07-18 fails at `0.033434 m` brush compression versus the `0.020 m`
maximum. This is evidence that M5 remains open, not a completed demonstration.
The inspected 44-frame exterior recording also shows that the current
`0.18 rad` yaw and `0.20 m` extension mapping keeps the head near the pane's
centre instead of visibly sweeping its full `0.81124 x 1.43 m` surface. The
planner's abstract clipped-swath result must not substitute for measured
physical head coverage.
[PR #172](https://github.com/MRiabov/robot_cleaner/pull/172) makes this evidence
boundary explicit for deterministic mounted cleaning. The historical workflow
commanded only each `cleaning_pass.end`; that behavior is retained as failure
history and is not the current executor.

A later 2026-07-19 remote run of the top-first executor also remains failed
evidence. It paused safely in `ALIGNING_BACKOFF`: the measured flexible head
needed a `0.063587 m` Cartesian correction, and the correction's rigid envelope
intersected the selected window lintel because the renderer had silently used
generic field-uncertainty defaults instead of the exact M8 review profile. The
video independently showed the green compliant particles detached at the sill
while the rigid head moved. The complete M8 scene shifted Genesis's global link
indices, exposing runtime brush attachment passing the robot-local
`cleaning_head` index. Runtime now uses the global link index, and the renderer
and analytic preflight share the explicit
`m5-mounted-clearance-exact-m8-review-v2` profile. These repairs await a fresh
remote run and human review; they do not accept either failed recording.

The next remote run visually verified that the global-index repair kept the
green brush attached throughout the lift and backoff. It passed
`ALIGNING_BACKOFF`, then failed safely during `ACQUIRING_CONTACT` when a
`0.074391 m` correction made the concentric rigid carrier overlap
`house.window.front.left.frame.top`. A cheap replay of the exact measured,
desired, and corrected coordinates reproduces that refusal. The `120 mm` brush
path remains unchanged; the `60 mm` carrier and camera move `30 mm` toward the
lower brush edge, creating `60 mm` compliant top overhang, and the predictive
rigid OBB carries the same axial offset. The recorded-coordinate replay passes
without permitting rigid frame contact. This repair still awaits another
motion-backed run and human review.

The following remote run cleared the shifted carrier and reached compressed
contact, but the policy then tried to remove compliant facade-normal deflection
with another full Cartesian correction. That command ran for `10.8 s` of
simulated motion and displaced the physically stabilized base `27.394 mm`, so
the unchanged `20 mm` drift gate paused safely. The stabilizers were already
deployed; the repair does not raise the drift limit or tune controller forces.
Contact motion now accepts facade-normal depth only from measured `2-20 mm`
brush compression and corrects pane-tangential error independently to `5 mm`.
The measured carrier, flexible mast, obstacles, base drift, and base tilt are
rechecked before accepting contact. Excessive compression has an explicit
water-off pause regression. A new remote run and human review remain required.

The subsequent run failed closed on a reported `0.332357 m` brush compression,
which visual geometry cannot produce. Runtime was comparing particle depth in
the world frame, so the head's ordinary translation from sill height to the
window top contaminated the compression value. `m3-r4-pbd-brush-v3` measures
exposed-particle depth in the moving, rotating `cleaning_head` frame. A
regression proves rigid translation and yaw produce zero compression and that a
`10 mm` local bristle displacement reports `10 mm`. This instrumentation repair
still requires a new remote recording and human review.

The next run produced a credible `21.688 mm` moving-frame compression, just
`1.688 mm` above the unchanged `20 mm` limit. The workflow had continued to the
nominal endpoint instead of terminating at first valid brush contact. The
limit is not widened. Acquisition now uses at-most `5 mm` approach steps and
stops as soon as measured compression is `2-20 mm`, tangential error is at most
`5 mm`, and measured clearance/base checks pass. A unit workflow test proves
that this first accepted sample precedes the nominal endpoint. Another remote
recording and human review remain required.

The next remote run entered `CLEANING`, executed 11 cleaning mast commands, and
then paused at `20.586 mm` compression, `0.586 mm` above the unchanged maximum.
The fine acquisition worked, but cleaning reconstructed the nominal contact
pose and slowly restored its facade-normal depth. The first accepted contact
now locks the panel's commanded normal coordinate; stroke waypoints change only
the pane-tangent coordinates. Missing feedback and sub-`2 mm` compression
during cleaning fail closed rather than falling through to geometric normal
correction. The failed MP4 is retained with SHA-256
`9257c5f2f3b91ccc4563d3e97878b0b520694ba11c6291cfae9001a869f193bd` and does
not satisfy review.

Review revision v10 then proved that the older geometric fall-through had
allowed acquisition without minimum compression. Six guarded approach commands
reached the nominal target with sub-`2 mm` compression, after which the gate
reported `34.169 mm` measured tracking error, including `66.733 mm` pane-
tangent error, before another command could be authorized. The workflow now
queues the same bounded tangent-only correction from a pre-command
`TRACKING_ERROR` assessment as it does after arrival and sends it through
`authorize_correction`; it neither corrects facade-normal error nor widens any
bound. The failed v10 MP4 SHA-256 is
`25f8d605b401e17f84171e1382fc092c96f8b4b2d84dd92f90f298b901beed3c`.

Review revision v11 ran to the scenario's 512-advance ceiling without leaving
`ACQUIRING_CONTACT`. It issued 510 successful mast commands because a completed
tangent correction with sub-`2 mm` compression stayed pending and was replayed
instead of allowing the next `5 mm` normal approach step. It produced no
cleaning result. The retained MP4 SHA-256 is
`db025578d01d25030c52c6d4f331599a184dbfcb7fe6f03f8369cd69a7253fe2`.
Commanded head coordinates are now separate from desired measured-contact
coordinates. The completed correction clears, its bounded tangent offset
persists across the next normal step, and a regression reaches valid `10 mm`
contact in two commands rather than looping. This repair has not been rendered.

Review revision v12 then completed acquisition, enabled water, and entered
`CLEANING`. Its second cleaning command measured `1.771 mm` compression and
paused below the unchanged `2 mm` minimum. The MP4 SHA-256 is
`3bad41999c298426424d9efb563d5e2efb3895afdded6ecdc5ace7969f16ad82`.
Contact loss now starts an at-most-two-cycle autonomous recovery: water turns
off, the same waypoint and tangent compensation are retained, normal contact is
reacquired in `5 mm` steps, and water resumes only after compression and
clearance pass. Exhaustion still pauses with `CONTACT_LOSS`.

Review revision v13 successfully executed two water-off recovery cycles and
returned to the same waypoint, but each stopped at the first sample above the
`2 mm` minimum. The resumed stroke fell to `1.771 mm` and then `1.376 mm`, so
the retry budget terminated correctly. The failed MP4 SHA-256 is
`c345148344f461bdcf142e564bfc79ae2586b6084c4de4ec0a9b3517b767de93`.
Acquisition and recovery now target `10 mm`, centered within the unchanged
`2-20 mm` hard band. Cleaning continues to accept all in-band contact.

Review revision v14 later measured `20.204 mm` during a tangent correction and
failed closed above the unchanged `20 mm` ceiling. Its MP4 SHA-256 is
`86e6fb98bcd33d8426d42e135706446dd9c8c51a3240294cc577927e04514d0f`.
Review revision v15 then exhausted the four-step release budget after water was
disabled; `20 mm` of backoff was insufficient for the compliant brush to relax
to the `10 mm` target. Its failed MP4 SHA-256 is
`9e7d1a5b6e7c72990432b7405d99cc02c3a4f91faa71e3ffd29f05ab56ba31f8`.
The executor now regulates at soft `5-15 mm` thresholds, samples contact motion
at no more than `50 mm` Cartesian intervals, and permits at most twelve guarded
`5 mm` water-off release steps. The hard `2-20 mm` acceptance band is unchanged;
crossing it still pauses and cannot be erased by later recovery.

Review revision v16 held the sampled maximum to `16.066 mm`, completed the
first panel and transitioned safely, then reached `9.276 mm` when reacquiring
the second-panel contact target. Requiring the nominal `10 mm` setpoint with no
tolerance made that safe arrival fail. Its failed MP4 SHA-256 is
`8a0e9b0cfa009f86b86038a07435b8639e8934f79ad8279999eca216985036bd`.
Acquisition now accepts `10 mm +/- 1 mm`; all regulation and hard limits remain
unchanged.

Review revision v17 showed that high-contact release must stop on re-entry into
the regulation band, not chase the nominal midpoint. After triggering at
`15.366 mm`, twelve consecutive backoffs oscillated between `14.404 mm` and
`16.873 mm`; its failed MP4 SHA-256 is
`aeeca5cf268c7f6f0b63fde8f46371e54e8ca6068a77a171194803b97e8b0047`.
High-contact recovery now resumes at the first sample at or below `15 mm`.

Review v18 resumed at `14.790 mm` but returned to `15.144 mm`, followed by a
`15.593-17.719 mm` release plateau. Review v19 inserted `0.5 s` holds and still
plateaued at `18.386 mm`; their failed MP4 SHA-256 values are
`a03138f623e891aa2d9a8672d069811173770a6db35492dc4e402a91b3038ff0` and
`bde0a4a4a58f75aaf14ff9dec9ccf5a6a40f92a2dd7983584eaecfe5d79b8648`.
The abandoned timed-hold extension is removed. High-side recovery now performs
the standard clearance-checked `80 mm` panel backoff with water off, then
reacquires the same waypoint; a command guard covers nominal `5 mm` backoff
increments plus measured Cartesian correction.
Review v20 stayed below `15.366 mm` but exhausted the twenty-command guard before
the corrected measured head reached the unchanged full-backoff pose. Its failed
MP4 SHA-256 is
`50e6f52bac8548cb32d00d3b36e73686bd32a6de9045b24b1a57f4166af0ec95`.
The decision guard is 32 commands; it does not expand the `80 mm` target.

Review v24 exposed a later contract conflation: the residential scene's
`250 mm` frame-clearing panel-transition backoff was also being used as the
water-off pressure-reset target. At `5 mm` guarded increments that target needs
at least 50 commands and therefore cannot complete within the unchanged
32-command recovery guard. The run paused at `55.79 s` with
`MOTION_FEEDBACK_INVALID`; its failed MP4 SHA-256 is
`1219c0fd4715610952bdc2d88cf528c3b13328425edc4b8f87177bd6e67e473d`.
Contact recovery now has an explicit `80 mm` reset target, while initial
alignment and panel transitions retain the separate `250 mm`
structural-clearance backoff.

The dependent remediation replaces that behavior with a window-level top-first
planner and deterministic Cartesian stroke interpolation at a maximum `0.25 m`
window-local waypoint spacing. Runtime
`SUCCEEDED` feedback now includes the measured terminal mast pose; the workflow
faults on missing or mismatched feedback, counts a pass only after every
waypoint is confirmed, and recomputes measured executed coverage from confirmed
strokes. The exact two-panel M8 assembly is rigidly transformed as a whole to a
declared cleaning base with the glass front at `x = 0.82 m`, lateral centre at
`y = 0.25 m`, and vertical centre at `z = 2.50 m`. Both panes and reachable
frame, mullion, reveal, lintel, and sill
members are collision participants; farther facade/roof context remains
kinematic. House-relative geometry is unchanged, and nominal brush contact
depth remains derived from the accepted R4 contact pose rather than from the
M8 failure result.

The guarded executor additionally subdivides nominal mounted-head motion at
`0.20 m`, below the clearance gate's `0.25 m` hard increment bound. Genesis now
publishes the actual six-point flexible centerline (five elastic bend stations
plus cleaning head) in the world frame. Authorization rejects stale, invalid,
elastically faulted, endpoint-inconsistent, or pivot-inconsistent centerline
state before checking uncertainty-inflated tool and mast envelopes against the
M8 facade and obstacle bounds. The tool is no longer approximated as a sphere:
the gate samples the asymmetric rigid-carrier/compliant-brush envelope every
`0.02 m`, aligned from the measured terminal mast tangent toward the predicted
target axis. The mast retains radial and hose inflation but uses a flat head
termination covered by that tool envelope. Initial alignment first lifts clear
away from the facade and only then approaches the top backoff, preventing the
projecting sill from being crossed by a shallow deployment pose. The error
budget sums base, target, geometry,
measured-state, future-flex, hose/tool, and safety allowances conservatively;
a regression proves that a metre-scale target-registration bound refuses motion
beside the facade, and a bent-centerline regression proves that a tree can block
the mast even when the nominal pivot-to-head axis is clear.

The residential review includes the selected M8 house/window geometry and the
source M8 front-tree, planter, and front-boundary vegetation bounds. Vegetation
is represented by its conservative generated bound in this renderer; a bound
that enters the mounted operating envelope becomes a rigid collision
participant, while distant context remains kinematic. This is predictive-
clearance evidence, not a claim that P0 models deformable branches or calibrated
real-world localization, wind, or mast uncertainty.

## Documentation Impact

This task document records the M4 provider dependency and pane-local coordinate
contract. The implementation plan remains the milestone owner; its M4/M5
dependency note matches the implemented adapter.

## Open Decisions And Escalation Points

- M4 owns the final safety decision schema, reason-code enum, parameter revision, and conservative freshness/uncertainty semantics. This implementation must adapt rather than fork those choices.
- Exact Genesis pane mounting and inverse kinematic mapping must preserve the pane-local contract. Any new coordinate-frame convention requires the owning simulation/runtime documentation or a decision record.
- Detailed water flow, dirt removal, calibrated bristle/force behaviour, and
  real cleaning quality remain excluded from P0. M3-R1's coarse compliant
  contact is required only to represent visible brush compression, clearance,
  recovery, and contact execution at bounded compute cost.

## Completion Checklist

- [x] Deterministic policy outcome is implemented.
- [ ] Final Genesis stabilizer/yaw/elevation/extension motion and compliant
  brush contact are qualified through `M3-R1/R1`-`R5`, and the single-pane
  `R6` scenario is rerun in `soft_contact` mode.
- [x] Success and meaningful failure paths are tested.
- [ ] Final `just check` and `just ci` pass at the `M3-R1` reacceptance revision.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and reviewer focus.
