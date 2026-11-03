# Mast guardrail plan

Status (2026-11-03): design reviewed; the mast guardrail press limits, the per-class mast guardrail keep-out check
clearance, the press release latch, and the adapter warning are confirmed, and
the feature specification is written at
`docs/runtime/features/mast-guardrail/` and awaits review. Two decisions remain
(the mast no-pressure effort estimate and the tips' allowed contacts when no target pane is declared), and no code
is written. This page is the design item the
owner scheduled on 2026-11-03 in
[runtime todo](../../docs/runtime/todo.md). The first measured case is
[the manual top-frame drag](manual-top-frame-drag.bug-report.md); the existing
rules are [cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression),
[10](../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side),
[13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble),
[14](../../docs/policy/features/cleaning/ADR.md#14-the-contact-bound-spends-the-measured-deflection-when-the-channel-is-available),
[runtime ADR 03](../../docs/runtime/ADR.md#03-human-and-autonomous-operators-drive-the-same-machine),
[04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine),
and `ARM-014` in [the product requirements](../../docs/prd.md#mast-and-reach).

Context and decisions:

- The asset is a mast that must touch one pane and its frame regions, and must
  never touch or load any other scene object.
- `ARM-014` already requires that an axis an obstruction holds stops being
  driven and that its pressing force stays inside a declared bound.
- `AUT-010` already requires zero critical safety failures, including no
  prohibited contact with glass, frame, or protected property.
  [Cleaning ADR 10](../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)
  defines it for wall returns and makes a measured contact a stroke failure.
  The product requirement is the rule; this design defines it for every scene
  object and every mast step: any contact between the mast, the head, or the tips
  and a scene object outside the current target pane and its frame regions is
  prohibited.
- [Cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  already bounds the press on the carrier's clearance, and
  [13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)
  already requires a preload above the wobble and below the carrier bound.
- What is missing is enforcement that is not owned by the cleaning plan, the
  policy, or the executor, and that therefore holds when a human operator holds
  a key. The measured case is a manual hold: no cleaning stroke, no plan, and
  nothing between the held key and the tuft stop.

This page is a plan, not the specification. The durable outcome is a new
runtime feature, `docs/runtime/features/mast-guardrail/`, because the mast guardrail owns
its own data models, its own decision, and its own test contract. The feature's
code is `src/robot_cleaner/runtime/features/mast_guardrail/`; the simulator
adapter calls the published mast guardrail and owns only the measurement and the servo
write. The parameter set stays in
[the mechanism data models](../../docs/simulation/hardware-definition/data-models.md),
because the bounds describe the machine, and the cleaning feature keeps the
mast guardrails in the plan and links to the mast guardrail instead of restating it. This page is
deleted when those are merged.

## The design in one page

The mast gets one **mast guardrail**: a mechanism-level check that every mast
step passes through, whatever operator sent the
[actuator command](../../docs/glossary.md#actuator-command). It has two
independent limits, checked in this order:

1. **Keep-out** (position, predictive): the boom and the rigid cleaning head
   may not enter any scene object; the full bristle tip envelope may enter only
   the current target pane and its frame regions. A step that would enter
   anything else is not applied; the axis holds at the measurement; the active
   operator can move away.
2. **Press bound** (load, reactive): the load the mast applies to whatever it is
   touching may not exceed the declared mast guardrail press limit. At the soft mast guardrail press limit the
   component of the step that would increase the load is not applied, while
   motion along the contact and away from it stays available. At the hard mast guardrail press limit
   the axis holds and the runtime raises a fault.

Both limits sit below the active operator, below the policy, and below the
cleaning executor, in the sense of
[runtime ADR 03](../../docs/runtime/ADR.md#03-human-and-autonomous-operators-drive-the-same-machine).
The mast guardrail keep-out check prevents the contact; the mast guardrail press limit bounds what the mast guardrail keep-out check
cannot see. Neither is a policy option, a workflow state, or a permission one
operator can outvote.

The reason is the measured case. A held `W` is a mast velocity command of
`0.10 m/s`; it does not carry a force, and the person has no force readout.
Once the tufts touch, the same held key integrates toward the wall until the
tuft slides bottom at `0.030 m` and the top rail carries about `100 N`. The
extension then sits at its `80 N` ceiling and the turret cannot drag the bed.
The cleaning executor never runs in that case. A mast guardrail that lives
only in the executor is therefore not a mast guardrail.

## D1. The mast guardrail is a mechanism limit, not a policy guardrail

**Proposed decision.** The mast guardrail runs at the actuator update, inside the adapter
and inside the real motion controller, on every control tick. It is the same
class as the mast command lead
([runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)):
a fixed mechanism behaviour that shapes how much of an accepted actuator command
the mechanism executes. It does not accept or refuse the actuator command; the
runtime still does that. It does not depend on which authority label the actuator
command carries.

The cleaning executor's plan and its tick check stay. They are the authoring and
credit layers, and they are the first line of defence: the plan keeps the lane
clear, and the executor refuses a waypoint that would enter a wall return. The
executor's measured wall contact becomes a witness that the mast guardrail failed, not
the only mast guardrail. The policy proposal is not a mast guardrail either; it does not stream
the motion.

**Why not the runtime actuator-command gate alone.** The gate sees the actuator
command before it is executed, but a press develops between commands: the adapter
ramps a target
over many ticks, and a position actuator command that is no longer refreshed
still walks toward its setpoint. A clamp in the gate cannot stop a setpoint
already installed. The mast guardrail has to sit where the applied pose and the measured
joints meet, which is the adapter / motion controller. The runtime still reads
the mast guardrail report and owns the fault.

**Where the code lives.** The mast guardrail's decision logic is a runtime feature: it
imports no simulator API and takes a typed mast guardrail input with the measured pose,
the per-axis head displacement the proposed step would produce, the contact
load, and the mast guardrail keep-out volume set. The simulator adapter measures those, calls the
mast guardrail, and applies the returned pose; the real motion controller does the same
with its own measurement. That keeps the mast guardrail testable with fakes and keeps the
adapter's authority where it is: the adapter still executes only what the
runtime accepted, and the mast guardrail only shapes how much of it the mechanism
executes.

**Why not compression only in the hardware.** The real machine does not measure
bristle compression; [cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
settles that. The mast guardrail's load channel is the **contact force**, with two
sources: the measured tuft force in the simulator, and the joint-effort residual
against a mast no-pressure effort estimate on the real machine. Compression is the
simulator's exact witness and the plan's design variable, not the only channel.

## D2. Keep-out: the mast never enters a non-target scene object

**Proposed decision.** The mast guardrail holds a `MastGuardrailKeepOutVolumeSet`: world-frame convex
volumes for every scene object with collision geometry, each with a named scene
object and a label. The simulator supplies each scene object's collision
geometry, or a conservative volume where the geometry is a mesh or a height map.
The house wall and its windows, the reveal, the lintel, the sill, downpipes,
vegetation, fences, vehicles, and the ground are all in the set. The simulator's
`ELEVATION_WALL` and `WINDOW_SILL` boxes are a subset, not the whole set. The
set has one exemption, and it applies to the bristle tips only: the boxes whose
id is the current target pane or one of its frame regions. Nothing else is
exempt, and no exemption applies to the boom or the rigid head. Off the
simulator the runtime fills the set from the estimated map, and an empty set is
reported as `UNKNOWN`, never as "clear".

The target pane and its frame members are the only allowed contacts: they are
the only places the bristle tips may touch, and the mast guardrail press limit is what limits
them. The target pane and its frame regions are for the tips only. The rigid head box and the carrier
are tested against every scene object, including the target pane and its frame,
because the rigid body never touches the glass; the carrier clearance of
[cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
keeps it off. The projecting sill is a mast guardrail keep-out check like the lintel, not a cleaning
target, and the lowest `0.25 m` stays best-effort (`CLN-009`). With no target
pane declared, the target pane and its frame regions are empty and every scene object is inside the mast guardrail keep-out volume set; that
case is an open decision below because it changes whether a human operator can
clean by hand without first naming the target.

For each control tick the mast guardrail takes the pose the proposed step would produce,
forms the boom's swept capsules, the head's rigid box, and the full bristle tip
envelope, and sweeps them over the step. It tests the swept bodies against each
volume inflated by the declared mast guardrail keep-out clearance. For each mast axis, the mast guardrail
computes that axis's contribution to the head displacement. An axis is held at
the measured
joint when its contribution would reduce the clearance below the bound; an axis
whose contribution is tangential or away is allowed. If the current pose is
already inside the clearance, only steps that increase the clearance are
allowed.

The boom, the head's rigid box, and the bristle tips are all tested. The tips
are the outer envelope, not the rigid carrier: a tuft that only just touches a
scene object is a contact, and the target pane and its frame are the only places
a tip is allowed to touch. The boom is not allowed to touch anything, including
the target: its clearance is the `BOOM_CLEARANCE_M` the plan already keeps. Each
body's sweep is the convex hull of that body at the measured pose and at the
proposed pose, so a step of `6 mm` at full extension cannot tunnel through a
`60 mm` reveal.

The set is built when the work area is installed, not rebuilt per tick: it is a
compact, bounded list of convex volumes near the mast, with a broad-phase
bounding volume around the boom's reach. The per-tick mast guardrail does not walk the
scene graph, rebuild geometry, or query the estimated map
([simulation timing](../../docs/simulation/simulation-loop/timing.md#hot-loop-rules));
the narrow phase tests only the volumes the broad phase admits. The per-tick
cost is measured and reported with the change.

Every mast guardrail keep-out volume carries its own clearance, and the class decides it:

| Class | Clearance | Why |
| --- | ---: | --- |
| General wall, fence, vehicle, tree, other property | `0.10 m` perpendicular | a robust stand-off; approaching a general wall closer than this does not buy anything |
| Window-owned return: reveal, lintel, sill | `0.010 m` at the face | the head must work close to the frame; this is the robust, not minimal, value |
| Current target pane and frame regions | tips only; rigid head at the carrier clearance, boom at `BOOM_CLEARANCE_M` | the brush has to touch the target, the rigid body never does |

The `0.10 m` general-wall clearance is the owner's call and is deliberately not
the minimal value. The `0.010 m` window-return clearance is the robust value
that replaces the earlier `0.005 m` value. The planner's `LaneEnvelope`
clearances (`0.010 m` cross, `0.050 m` along) remain the plan-side margins; the
mast guardrail is the last line and the plan is not asked to be the guarantee.

**Consequence.** A held key that drives the head at a reveal or any other scene
object stops at the declared clearance and reports `KEEP_OUT` with the named
scene object; the key stays held, the active operator moves away, and the move
continues. A measured contact between the head or a tuft and any geom outside the
target pane and its frame regions records a `PROPERTY_CONTACT` warning: the mast guardrail was supposed to prevent it,
so a contact means
the mast guardrail, the geometry set, or the step budget failed.

## D3. Press bound: the contact force is the limit; the deepest tuft is the backstop

**Confirmed decision.** The mast guardrail press limit is a force first, because the load on the
glass, seal, and frame is what the bound is for. The compression is the
mechanism's backstop: a depth ceiling on the deepest engaged tuft, because the
bed is convex and a bed loaded on one edge reports a near-zero mean (the backend
already reports both). The mean is not the channel. Whichever bound is reached
first holds.

- **Soft bound (confirmed):** the cleaning press — the preload a pass needs and
  no more. `10 N` total contact force, with a `0.006 m` deepest-tuft backstop.
- **Hard bound (confirmed):** the declared mechanism limit below the force that
  bends the mast or damages the glass, seal, or frame. `20 N` total contact
  force, with a `0.012 m` deepest-tuft backstop. The declared maximum `0.020 m`
  and the tuft stop `0.030 m` stay above it and are last resorts, not working
  points.

The simulator's tuft force is exact. The real machine's brush-pose channel has a
`5 mm` head-position error at `6.5 m`, the same order as the `6 mm` soft
compression, so a position-only mast guardrail press limit is not trustworthy at second-floor
reach. The primary real-machine channel is therefore a direct 3-axis contact
sensor at the brush mount; the carrier gap and the effort residual are
fallbacks. Position is still what the mast guardrail keep-out check and the stall use, where the
`0.10 m` and `0.010 m` clearances tolerate the error.

The force is the portable quantity. The compression that produces a force
depends on the brush material and on how many tufts engage: the simulator's
declared `100 N/m` per tuft is a data model, and the real brush's stiffness is a
P2 measurement. A compression-only bound would move with the brush; a force
bound does not. The compression backstop is re-derived from the current brush's
stiffness, and it is what keeps one tuft off its `0.030 m` slide stop when the
bed is loaded on an edge.

At the measured `16` engaged tips the proposed pair is about `0.006 m` and
`0.012 m`, so the force and compression bounds meet there; the plan's `0.005 m`
design compression is about `8 N` and sits inside the soft mast guardrail press limit. A wider pair
(`0.005`/`0.015 m`, about `8`/`24 N`) gives more reaction margin; a tighter pair
(`0.005`/`0.010 m`, about `8`/`16 N`) stops sooner. The plan recommends the middle
pair because the gap between the soft and hard mast guardrail press limits is the margin the hard
bound exists to spend on servo lag.

**Provisional until P2.** The hard mast guardrail press limit is a declared mechanism envelope, not a
measured glass or seal limit. The question in
[the product requirements](../../docs/prd.md#open-questions) — what force cleans
without risking the glass, the seal, or the frame — is still open. Both values are
versioned parameters with a `PROVISIONAL` status, and the P2 measurement replaces
them. In simulation the declared maximum compression, the tuft stop, and the
actuator ceilings remain the absolute backstops, so a provisional force bound
cannot let the simulated mechanism exceed them.

The soft mast guardrail press limit is the same on the target pane and on an obstruction. The target
is where the design press is wanted; an obstruction should be stopped by the
mast guardrail keep-out check before the mast guardrail press limit is reached.

At the soft mast guardrail press limit, the mast guardrail holds the mast axes whose proposed step has a
component **toward** the contact. It leaves the axes whose step is tangential or
away, so a lateral stroke along a frame at the design press still moves. This is
the measured defect: the lateral move was correct; the press was the defect, and
stopping only the normal component makes `A` slide instead of drag.

At the hard mast guardrail press limit, the mast guardrail holds every axis whose step would increase the
load and reports `PRESS_HARD`. The runtime maps that to
`BRUSH_CONTACT_FORCE_LIMIT` and enters fault lockout. The soft mast guardrail press limit is a normal
operating clamp: it is reported, it is visible in the readout, and it does not
take control away.

The mast guardrail re-bases the held axis onto the measurement, exactly as the lead does
for a released or reversed push
([runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)).
A hold that kept the applied pose ahead of the joints would be the wound-up
spring the lead decision rejects; the mast guardrail must not reintroduce it.

Hysteresis is required so a hold does not chatter: the soft mast guardrail press limit releases a
small distance below the value that engaged it (proposed `2 N` of load or
`0.001 m` of compression). Backing away is always allowed and never hysteretic.

**Where the numbers came from.** [The measured case](manual-top-frame-drag.bug-report.md#candidate-bounds-not-a-decision)
proposed `0.005`/`0.010 m` (about `8`/`16 N` on the measured engagement) as a
starting pair. This design keeps the `0.005 m` design compression as the pass's
target, moves the bound to force, and widens the hard side to `0.012 m`/`20 N`
so the hard mast guardrail press limit has room to absorb the `10 ms` tick, the servo lag, and the
approach speed. The reaction margin is the measured overshoot reported with the
change that sets the values. A clamp that stops exactly at the soft mast guardrail press limit would
leave no room for the servo to stop.

**What the published guidance says.** The glass-cleaning guidance does not give
a glass-fracture force, because a brush does not fracture glass at these loads.
It gives a cleaning rule: apply the solution, agitate lightly with a
non-abrasive brush, and use the **minimum brush pressure required to provide
effective cleaning**
([Vitro](https://www.vitroglazings.com/media/j3moz55w/tech_doc_144.pdf);
[NGA/GANA FB01](https://www.glass.org/sites/default/files/2023-12/FB01-00_2023_Proper_Procedures_Cleaning_Architectural_Glass_Products.pdf)).
The damage mode in that guidance is scratching by trapped abrasive particles and
by metal or hard tools, not a steady normal load. The material numbers agree:
soda-lime glass has a Vickers hardness of about `5.8 GPa`, a compressive strength
of `1.3` to `2.2 GPa`, and a design bending strength of `19` to `77 MPa` for
annealed to tempered glass ([NGA FM05](https://www.glass.org/sites/default/files/2023-07/FM05-12_2023_Physical_Mechanical_Properties_Typical_Soda_Lime_Float_Glass.pdf)),
so `10` to `20 N` spread over the bed is orders of magnitude below the glass
limit. A uPVC window profile has a tensile strength of `50` to `75 MPa`
([recycled PVC study](https://www.sciencedirect.com/science/article/pii/S2773207X25000399)),
so the frame is not force-limited either; abrasion is its risk. The seal and
frame are protected mainly by the mast guardrail keep-out check and by drying the cleaning solution,
not by the normal-force bound.

That makes the force bound a **cleaning and mechanism** bound, not a
glass-fracture limit: the minimum press that engages the brush, below the load
that drags the mast or bottoms the tufts. A `20 N` hard mast guardrail press limit is conservative
relative to the glass. Trapped abrasive particles are a separate hazard the
mast guardrail cannot see; pre-wetting and a clean brush are the mitigation, and they
belong with the cleaning procedure rather than this mast guardrail. The P2 measurement is
therefore about brush stiffness and seal/frame wear, not a glass-fracture force.

## D4. The load channel is measured, and a missing channel does not press

**Proposed decision.** The mast guardrail reads a `MastGuardrailPressObservation` with a
magnitude, a direction, a source, and a measured-at time. The source is one of:

- `TUFT_FORCE`: the simulator's engaged tuft forces, summed along each tuft's
  axis. Exact in the simulator, and the channel that proves the force bound and
  the compression backstop together.
- `EFFORT_RESIDUAL`: the measured joint effort minus the mast no-pressure effort estimate at
  the same pose. The hardware channel; `ARM-014` names the pressing force, and
  the cleaning executor already takes a mast no-pressure effort estimate per waypoint.

The mast guardrail does not act on a commanded gap, a modelled pose, or a position error.
A position bound is the dangerous version: a position error either stops the
brush short of the glass or lets it press through the bound, and the measured
case already carried a `50 mm` model-to-actual gap without the tuft force
following it.

A missing, stale, or invalid channel is not zero load. The mast guardrail reports
`CHANNEL_UNAVAILABLE`, holds the axes into the target pane's face and allows the
away step; the runtime refuses the next
mast actuator command with the existing missing or stale safety-input reason
rather than letting the active operator press on an unmeasured contact. Free-space
motion is still allowed when the mast guardrail keep-out check is known and the head is outside the
contact envelope; the exact behaviour is an open decision.

## D5. Reporting, faults, and recovery

The mast guardrail returns a `MastGuardrailReport` with the per-axis mast guardrail status, the held
axes, the measured press, the bound it reached, and the named scene object. It
travels in the simulation snapshot and in the runtime state snapshot, so the manual
readout, the session log, the cleaning result, and the safety review all read the
same report.

| Guard status | What the machine does | What the runtime does |
| --- | --- | --- |
| `FREE` | full accepted step | nothing |
| `KEEP_OUT` | holds the axes entering the box; tangential and away steps allowed | reports the named scene object and the clearance; no fault |
| `PRESS_SOFT` | holds the axes pressing; tangential and away steps allowed | reports the measured press and the bound; no fault; keeps control with the active operator |
| `PRESS_HARD` | holds every axis that would increase the load | `BRUSH_CONTACT_FORCE_LIMIT`, halt, fault lockout |
| `CHANNEL_UNAVAILABLE` | holds the axes into the target pane's face; allows the away step | refuses the next mast actuator command with the missing/stale safety-input reason |
| measured non-target contact | stops the stroke | `PROPERTY_CONTACT` warning; the stroke is refused, no lockout; the mast guardrail failed to predict |

Backing away is always allowed: a step that increases the distance from the
held box or reduces the measured press is applied even in `PRESS_HARD` before
the fault locks the machine. Recovery after a fault is the existing fault reset
and `DISABLED` path. A prevention clamp (`KEEP_OUT` or `PRESS_SOFT`) stops the
stroke and the executor re-observes at the next safe interruption point. A
measured pose already inside a no-touch area is a retreat, not a pause: the
executor commands the escape before it re-observes, and the stroke does not
resume until the clearance is restored. The plan does not invent a second
recovery path.

## D6. One report, every case

The mast guardrail is evaluated on every applied mast step. The actuator-command path does
not change: a mast pose command still installs a setpoint, a mast velocity
command still integrates into the applied pose, and `halt_motion` still holds the
measurement.

| Case | Actuator-command path | Keep-out | Press bound |
| --- | --- | --- | --- |
| Human held key in mast operation | mast velocity | holds the axis entering a return | soft clamp on the toward axes |
| Autonomous alignment | mast pose | same | soft clamp |
| Cleaning waypoint | mast pose from the executor | same | soft clamp; the executor's press plan is inside the bound |
| Frame stroke beside a reveal | mast pose | tangential axis allowed, so the side wipe continues | soft clamp |
| Downward stroke under load | mast pose | same | soft clamp; the retraction axis is not mistaken for a press |
| Return and retraction | mast pose | away steps always allowed | away steps always allowed |
| Halt, pause, e-stop | halt | no step | holds the measurement |
| Recovery after a fault | mast velocity | away steps allowed | away steps allowed |

The current extension-section sequencing already holds a lower section when the
tip has not arrived. The mast guardrail sits above that: it decides the total extension
step first, and the section split keeps its own rule. The two do not duplicate
each other.

## D7. What this design does not claim

- It does not claim the machine can see the scene objects it may not touch off the
  simulator. The mast guardrail keep-out volume set is a declared map of every non-target scene object;
  where that map comes from is the open gap already named in
  [runtime todo](../../docs/runtime/todo.md). Until it exists, the simulator's
  scene is the only complete mast guardrail keep-out check and the mast guardrail press limit is the off-simulator
  fallback.
- It does not claim the mast guardrail press limit is a measurement of compression on the real
  machine. Compression is the simulator's exact channel and the plan's design
  variable; the hardware channel is the effort residual.
- It does not replace the carrier-gap bound of
  [cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  or the preload of [ADR 13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble).
  The mast guardrail is the mechanism invariant those decisions assume.
- It does not choose the final numeric bounds. It proposes the pair and names
  the measurement that closes it.

## PR 1 - the specification change

Status: written; awaiting review. Goal: the mast guardrail has one home in the
specification before any code moves.

In scope:

- The six feature documents at `docs/runtime/features/mast-guardrail/`, with the
  outcome, the requirements and acceptance, the data models, the decisions, the
  test contract, and the file trees. The feature is linked from
  [the runtime features index](../../docs/runtime/features/README.md), the
  router table, and [the file trees](../../docs/general-architecture/file-trees.md).
- A new decision in [runtime ADR](../../docs/runtime/ADR.md) that states D1 and
  D5: the mast guardrail is a mechanism limit, applies to every operator and every mast
  step, and reports through the snapshot.
- A new `MastGuardrailParameters` entry in
  [the mechanism data models](../../docs/simulation/hardware-definition/data-models.md)
  with the soft and hard mast guardrail press limits, the mast guardrail keep-out clearance, the hysteresis,
  and the source of each channel. The numbers are the owner's call.
- A section in [the MuJoCo backend document](../../docs/simulation/backend-mujoco.md)
  describing the per-tick evaluation beside the mast lead and the blocked-axis
  report.
- The cleaning decisions link to the mast guardrail instead of restating it:
  [ADR 10](../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)
  keeps the plan-side lane rule and the contact failure; [ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  and [13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)
  keep the press plan and the preload. The general bound has one home.
- Glossary entries for **guardrail**, **mast guardrail**, **navigation
  guardrail**, **mast guardrail keep-out volume**, **mast guardrail keep-out
  volume set**, **mast guardrail keep-out clearance**, and **mast guardrail
  press limit**.
- The definition of **prohibited contact** in
  [the safety review](../../docs/runtime/safety-review.md) and the
  [policy qualification data model](../../docs/evaluation/features/policy-qualification/data-models.md):
  the `AUT-010` phrase means any contact between the mast, the head, or the tips
  and a scene object outside the current target pane and its frame regions. It
  is counted in `critical_safety_failures`, so the policy qualification report
  has a code to count rather than a phrase to interpret.
- The runtime todo row shrinks to the off-simulator scene object map and the
  chassis-drive half of the action guardrail, which this plan does not cover.

Acceptance: `uv run --locked pre-commit run --all-files` passes, the confirmed
bounds and clearances are recorded in the feature documents, and the
`PROPERTY_CONTACT` warning is recorded as a warning, not a fault.

Out of scope: code.

## PR 2 - the mast guardrail press limit

Goal: no operator can load the brush past the declared bound, in the simulator,
on any mast actuator-command path.

In scope:

- `MastGuardrail`, `MastGuardrailObservation`, `MastGuardrailDecision`, `MastGuardrailReport`,
  `MastGuardrailState`, `MastGuardrailReason`, and `MastGuardrailAxis` in
  `src/robot_cleaner/runtime/features/mast_guardrail/`. The mast guardrail takes the
  measured pose, the per-axis head displacement, the contact load, and the
  mast guardrail keep-out volume set; it returns the pose the adapter may apply. It imports no
  simulator API, and the adapter maps `ActuatorId` to `MastGuardrailAxis` at the
  call point.
- The adapter evaluates the mast guardrail after `MastPose.advance` and before the servo
  targets are written, so a held key is clamped on the same tick.
- The tuft-force channel in the simulator; the effort-residual channel with a
  mast no-pressure effort estimate in the runtime-facing contract.
- The report in `SimulationRuntimeStateSnapshot`, the runtime state snapshot, and
  the manual readout.
- The hard-bound fault mapping.
- Tests: the manual top-frame drag on seed `801` (compression stays inside the
  bound, the extension does not sit at its ceiling, and `A` still moves the
  brush); the same hold on the lintel; an autonomous mast pose command past the
  bound; a downward stroke under load; a reversed or released hold re-bases on
  the measurement.

Acceptance: the seed `801` manual case and the autonomous case above both pass
headless, and the cleaning pass still seats inside the accepted compression
range.

Out of scope: the mast guardrail keep-out check geometry, the off-simulator channel.

## PR 3 - the mast guardrail keep-out check

Goal: no mast step enters a declared non-target scene object, from any operator.

In scope:

- `MastGuardrailKeepOutVolumeSet` and the named scene objects, with the target pane and its frame
  regions as the only allowed contacts.
- The scene's collidable scene objects passed to the backend at build time, minus
  the target pane and its frame regions; the mast guardrail's swept boom, head, and tip test.
- The per-axis hold and the `KEEP_OUT` report.
- The measured non-target contact witness, over every geom the head or a tuft
  can touch, not only the window-owned returns.
- Tests: a held key into a reveal, the lintel, the house wall, a downpipe, and a
  tree at seed `801` (no contact sensor, the head stops at the clearance,
  lateral motion along the face still moves); a boom placed against a wall; an
  autonomous pose into another window; a cleaning run with zero non-target
  contact.

Acceptance: the seed `801` frame run reports no non-target contact and no force
fault, the manual holds above stop without touching, and the mast guardrail's per-tick
wall time is measured and reported against the step-time budget.

Out of scope: where the off-simulator scene object map comes from; that stays in
the runtime todo.

## PR 4 - the off-simulator scene object map

Goal: the mast guardrail keep-out check is not a simulator-only claim.

In scope: the source of the non-target scene objects off the simulator (a stored job
site map or a sensor), its freshness, and its `UNKNOWN` behaviour. This is the
open item the todo already names; it is deliberately not designed here.

## Order and handoff

1. PR 1 (specification) merges first. The bounds, the per-class clearances, and
   the warning severity are already confirmed; the remaining decisions do not
   change the mast guardrail at the actuator update.
2. PR 2 (press) lands before PR 3 (mast guardrail keep-out check). The mast guardrail press limit is the case that
   is measured; the mast guardrail keep-out check is the stronger guarantee and needs the scene
   boxes passed to the backend.
3. PR 4 waits for the scene object-map decision.

The next implementing change must not:
- put the mast guardrail in the cleaning executor or the policy and call it general; the
  manual path is the measured defect;
- bound the mean compression; the deepest tuft is the load the target feels;
- let a hold leave the applied pose ahead of the measurement; the mast guardrail
  re-bases like the lead;
- treat a missing load channel as zero load;
- turn `KEEP_OUT` or `PRESS_SOFT` into a fault; they are normal clamps and the
  active operator keeps control;
- turn a measured non-target contact into a fault; it is a warning, the stroke
  is refused, and the machine keeps running;
- remove the executor's wall-return check; it remains the plan-side and credit
  rule and the witness that the mast guardrail failed.

## Confirmed decisions

- **Soft mast guardrail press limit:** `10 N` total contact force, `0.006 m` deepest-tuft
  backstop. Confirmed 2026-11-03.
- **Hard mast guardrail press limit:** `20 N` total contact force, `0.012 m` deepest-tuft
  backstop. Confirmed 2026-11-03; provisional against the P2 brush-stiffness and
  seal/frame-wear measurement.
- **General-wall clearance:** `0.10 m` perpendicular from the face. Confirmed
  2026-11-03; deliberately robust, not minimal.
- **Window-owned return clearance:** `0.010 m` at the face. Confirmed
  2026-11-03.
- **Target pane and frame:** tips only; the rigid head keeps the carrier
  clearance and the boom keeps `BOOM_CLEARANCE_M`. Confirmed with the same
  decision.

## Open decisions for the owner

Settled on 2026-11-03:

- **The general-wall clearance is `0.10 m`.** The `0.06 m` `BOOM_CLEARANCE_M` is
  a different class: the boom's clearance to the target window's own members,
  not to a general wall.
- **The mast guardrail keeps the press release hysteresis.** It is the mast guardrail's only
  state, carried in `MastGuardrailLatch` and cleared by `reset()`. The mast guardrail keep-out check has
  no hysteresis.
- **A measured non-target contact is the adapter's witness, and it is a
  warning.** The adapter owns the geom-to-scene-object map and records
  `PROPERTY_CONTACT` without a lockout; the mast guardrail stays predictive and
  force-based.

Still open:

- **The source of the mast no-pressure effort estimate on the real machine.**
  Recommended: a measured hold at the start of each push, as the cleaning
  executor already takes, with a model-derived gravity and hose term as the
  fallback. The alternative is a purely model-derived estimate. The choice
  changes whether the mast guardrail can run on hardware before the brush-pose channel is
  available.
- **Whether hand cleaning must name the pane.** With no target, the tips may
  touch nothing and unobstructed motion is still allowed; the open part is
  whether a human operator cleaning by hand has to name the pane first.
- **The off-simulator scene object map.** This is PR 4, not a P0 blocker; the
  simulator's scene is the complete set.
- **One home for `boom_clearance_m`.** The plan's `BOOM_CLEARANCE_M` and the
  mechanism parameter are the same value. The mechanism parameter set is the
  proposed home, with the plan importing it.
