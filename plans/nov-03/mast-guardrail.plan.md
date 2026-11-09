# Mast guardrail plan

Status (2026-11-03): the specification is written and committed; no code is
written. The two remaining owner decisions are the mast no-pressure effort
estimate on the real machine and whether hand cleaning must name the pane before
the mast moves. The first measured case is
[the manual top-frame drag](manual-top-frame-drag.bug-report.md). The durable
rules are [runtime ADR 05](../../docs/runtime/ADR.md#05-the-mast-guardrail-bounds-the-press-and-keep-out-below-every-operator),
[cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression),
[10](../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side),
[13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble),
[14](../../docs/policy/features/cleaning/ADR.md#14-the-contact-bound-spends-the-measured-deflection-when-the-channel-is-available),
[the glossary guardrail family](../../docs/glossary.md#guardrail), and
`ARM-014` in [the product requirements](../../docs/prd.md#mast-and-reach).

This page is a plan, not the specification. The durable outcome is
`docs/runtime/features/mast-guardrail/`. The feature's code is
`src/robot_cleaner/runtime/features/mast_guardrail/`; the simulator adapter
calls the published mast guardrail and owns only the measurement and the servo
write. `MastGuardrailParameters` stays in
[the mechanism data models](../../docs/simulation/hardware-definition/data-models.md),
because the numbers describe the machine. This page is deleted when the batch
closes.

## The measured case

A person cleaned `house.window.front.centre-east` by hand along the top frame.
`A` moved the brush `0.43 m`, then stopped; the key stayed held, the readout kept
taking input, and the mast bent visibly.

| quantity | measured |
| --- | --- |
| deepest tuft | `0.030 m`, at the slide stop |
| mean compression | `0.010 m` |
| engaged tips | `16` |
| top-rail contact | about `100 N` |
| tip extension effort | its `80 N` ceiling |
| head deflection | `0.15 m` |

The direction was right: in free air the same key moves the brush `0.20 m/s`
along world `-x` with sub-millimetre drift, and the measured and rigid
Jacobians agree within a few percent. The defect is the load. `W` asks for a
brush direction at `0.10 m/s`, not a bounded press; once the tufts touch, the
same held key integrates toward the wall until the tuft slides bottom. `A` then
drags that overpressed bed along the rail, the tip section sits at its `80 N`
ceiling, and the turret cannot drag it.

The second defect at the same pose is the mast command lead: the commanded
extension wound up `1.19 m` past the measured one, so a reversal took `6.95 s`.
That defect is fixed in code (`5eeed785`, `8870d979`): the applied pose is
bounded against the measured joints and re-based when the push ends or reverses.
The mast guardrail is the remaining fix.

## The design in one page

The **mast guardrail at the actuator update** is one member of the
[guardrail](../../docs/glossary.md#guardrail) family and one level of the mast
guardrail. Every applied mast step passes it, whatever human or autonomous
operator sent the actuator command. It has two independent limits, checked in
this order:

1. **Mast guardrail keep-out check** (position, predictive): the boom and the
   rigid head may not enter any scene object; the bristle tip envelope may enter
   only the current target pane and its frame regions. A step that would enter
   anything else is not applied; the axis holds at the measurement; the active
   operator can move away.
2. **Mast guardrail press limit** (load, reactive): the contact force the brush
   applies may not exceed the declared limit. At the soft mast guardrail press
   limit the step component that would increase the load is not applied, while
   motion along the contact and away from it stays available. At the hard mast
   guardrail press limit the axis holds and the runtime raises a fault.

The mast guardrail in the plan and the mast guardrail at the actuator update are
the same rule at two levels, in the sense of
[runtime ADR 03](../../docs/runtime/ADR.md#03-human-and-autonomous-operators-drive-the-same-machine).
The plan keeps the lane and working position outside the returns; the
actuator-update level is the invariant that also sees a held key.

The mast guardrail keep-out check prevents the contact; the mast guardrail
press limit bounds what the mast guardrail keep-out check cannot see. Neither is a policy option, a workflow state, or a
permission one operator can outvote.

The design compression is `0.005 m`, about `8 N` over the measured engagement.
The soft mast guardrail press limit is `10 N`; the hard limit is `20 N`. The
declared maximum `0.020 m` and the tuft stop `0.030 m` stay above the working
range and are last resorts.

## D1. The mast guardrail at the actuator update is a mechanism limit

**Decided.** The mast guardrail at the actuator update runs inside the adapter
and the real motion controller, on every control tick. It is the same class as
the mast command lead
([runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)):
a fixed mechanism behaviour that shapes how much of an accepted actuator command
the mechanism executes. It does not accept or refuse the actuator command; the
runtime keeps that authority. It does not depend on which authority label the
actuator command carries.

The guardrail family is not mechanism-only: a guardrail can sit at any level,
and the mast guardrail in the plan is the authoring level. The measured defect is
at the actuator update, because a press develops between commands and a plan
cannot guard a manual hold.

**Why not the runtime actuator-command gate alone.** The gate sees the actuator
command before it is executed, but the adapter ramps a target over many ticks,
and a position actuator command that is no longer refreshed still walks toward
its setpoint. A clamp in the gate cannot stop a setpoint already installed. The
mast guardrail has to sit where the applied pose and the measured joints meet,
which is the adapter or motion controller. The runtime still reads the report
and owns the fault.

**Where the code lives.** The decision logic is a runtime feature: it imports no
simulator API and takes a typed mast guardrail input with the measured pose, the
per-axis body poses the proposed step would produce, the contact load, and the
mast guardrail keep-out volume set. The adapter measures those, calls the mast
guardrail, and applies the returned pose. The adapter still executes only what
the runtime accepted; the mast guardrail only shapes how much of it the
mechanism executes.

**Why not compression only on the hardware.** The real machine does not measure
bristle compression; [cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
settles that. The load channel is the contact force: the measured tuft force in
the simulator, and a direct 3-axis contact sensor on the real machine, with the
carrier gap and the effort residual as fallbacks.

## D2. The mast guardrail keep-out check covers every non-target scene object

**Decided.** The mast guardrail holds a `MastGuardrailKeepOutVolumeSet`: an
oriented box for every scene object with collision geometry, each with a named
scene object, a class, its mast guardrail keep-out clearance, and whether the
bristle tips may enter it. The simulator supplies each scene object's collision
geometry, or a conservative box where the geometry is a mesh or a height map.
The house wall and its windows, the reveal, the lintel, the sill, downpipes,
vegetation, fences, vehicles, and the ground are all in the mast guardrail
keep-out volume set. The simulator's
`ELEVATION_WALL` and `WINDOW_SILL` boxes are a subset, not the whole set.

The target pane and its frame regions are the only exemption, and it applies to
the bristle tips only. The boom and the rigid head have no exemption. The target
pane and its frame regions are the tips' only allowed contacts; the mast
guardrail press limit bounds them.

For each control tick the mast guardrail forms the boom's capsules, the head's
rigid box, and the full bristle tip envelope at the measured pose and after each
axis alone, and tests the convex hull over the proposed subset. It evaluates the
eight axis subsets. When the measured pose is outside every mast guardrail
keep-out volume's clearance, it applies the safe subset with the most moving
axes; ties go to the greatest minimum clearance, then to `YAW`, `ELEVATION`,
`EXTENSION`. A full step outside every volume is always applied. When the
measured pose is inside a mast guardrail keep-out volume's clearance, the
objective is escape: the admissible subset with the greatest minimum clearance,
where admissible means no volume's clearance is reduced and the minimum strictly
increases. If no subset is admissible, every axis holds and the report names the
blocking scene objects.

An axis contribution is held when it would reduce a clearance below that
volume's limit. An axis whose contribution is tangential or away is allowed.
When the measured pose is already inside, only the escape is allowed.

The set is built when the work area is installed and rebuilt when the target
window changes, not per tick. It is a compact, bounded list of convex volumes
near the mast, with a broad-phase volume around the boom's reach. The per-tick
mast guardrail does not walk the scene graph, rebuild geometry, or query the
estimated map
([simulation timing](../../docs/simulation/simulation-loop/timing.md#hot-loop-rules));
the narrow phase tests only the volumes the broad phase admits. The per-tick
cost is measured and reported with the change.

Every mast guardrail keep-out volume carries its own mast guardrail keep-out
clearance, and the class decides it:

| Class | Mast guardrail keep-out clearance | Why |
| --- | ---: | --- |
| General wall, fence, vehicle, tree, other property | `0.10 m` perpendicular | a robust stand-off; approaching a general wall closer buys nothing |
| Window-owned return: reveal, lintel, sill | `0.010 m` at the face | the head must work close to the frame; the robust, not minimal, value |
| Current target pane and frame regions | tips only; rigid head at the carrier clearance, boom at `boom_clearance_m` | the brush has to touch the target, the rigid body never does |

`boom_clearance_m` is `0.06 m`, the same value the plan calls
`BOOM_CLEARANCE_M`; it is the boom's clearance to the target window's own
members, not to a general wall. The planner's `LaneEnvelope` clearances
(`0.010 m` cross, `0.050 m` along) remain the plan-side margins.

A mast guardrail keep-out volume set with no volumes is reported as `UNKNOWN`,
never as safe. It holds every axis and reports `CHANNEL_UNAVAILABLE` with
`KEEP_OUT_UNKNOWN`. The alternative — unobstructed motion with no known scene
object — is the open decision below.

**Consequence.** A held key that drives the head at a reveal or any other scene
object stops at the declared clearance and reports `KEEP_OUT` with the named
scene object; the key stays held, the active operator moves away, and the move
continues. A measured contact between the head or a tuft and a scene object
outside the target pane and its frame regions records a `PROPERTY_CONTACT`
warning: the mast guardrail was supposed to prevent it, so the contact means the
mast guardrail, the geometry set, or the step budget failed.

## D3. The mast guardrail press limit is a force; compression is the backstop

**Confirmed decision.** The mast guardrail press limit is a force first, because
the load on the glass, seal, and frame is what the limit is for. Compression is
the mechanism backstop: a depth ceiling on the deepest engaged tuft, because the
bed is convex and a bed loaded on one edge reports a near-zero mean. The mean is
not the channel. Whichever is reached first holds.

- **Soft mast guardrail press limit (confirmed):** `10 N` total contact force,
  with a `0.006 m` deepest-tuft backstop.
- **Hard mast guardrail press limit (confirmed):** `20 N` total contact force,
  with a `0.012 m` deepest-tuft backstop. The declared maximum `0.020 m` and the
  tuft stop `0.030 m` stay above it and are last resorts, not working points.

The simulator's tuft force is exact. The real machine's brush-pose channel has a
`5 mm` head-position error at `6.5 m`, the same order as the `6 mm` soft
compression, so a position-only mast guardrail press limit is not trustworthy at
second-floor reach. The primary real-machine channel is a direct 3-axis contact
sensor at the brush mount; the carrier gap and the effort residual are
fallbacks. Position is still what the mast guardrail keep-out check and the
stall use, where the `0.10 m` and `0.010 m` clearances tolerate the error.

The force is the portable quantity. The compression that produces a force
depends on the brush material and how many tufts engage: the simulator's
declared `100 N/m` per tuft is a data model, and the real brush's stiffness is a
P2 measurement. A compression-only limit would move with the brush; a force
limit does not. The compression backstop is re-derived from the current brush's
stiffness, and it keeps one tuft off its `0.030 m` slide stop when the bed is
loaded on an edge.

At the measured `16` engaged tips the pair is about `0.006 m` and `0.012 m`, so
the force and compression limits meet there; the `0.005 m` design compression is
about `8 N` and sits inside the soft limit. A wider pair (`0.005`/`0.015 m`,
about `8`/`24 N`) gives more reaction margin; a tighter pair (`0.005`/`0.010 m`,
about `8`/`16 N`) stops sooner. The middle pair leaves the gap between the soft
and hard limits as the margin the hard limit spends on servo lag.

**Provisional until P2.** The hard mast guardrail press limit is a declared
mechanism envelope, not a measured glass or seal limit. The question in
[the product requirements](../../docs/prd.md#open-questions) — what force cleans
without risking the glass, the seal, or the frame — is still open. Both values
are versioned parameters with a `PROVISIONAL` status, and the P2 measurement
replaces them. In simulation the declared maximum compression, the tuft stop,
and the actuator ceilings remain the absolute backstops, so a provisional force
limit cannot let the simulated mechanism exceed them.

The soft mast guardrail press limit is the same on the target pane and on an
obstruction. The target is where the design press is wanted; an obstruction
should be stopped by the mast guardrail keep-out check before the press limit is
reached.

At the soft mast guardrail press limit, the mast guardrail holds the axes whose
proposed step has a component into the contacted face (`contact_normal`). It
leaves the axes whose step is tangential or away, so a lateral stroke along a
frame at the design press still moves. This is the measured defect: the lateral
move was correct; the press was the defect, and stopping only the normal
component makes `A` slide instead of drag.

At the hard mast guardrail press limit, the mast guardrail holds every axis whose
step would increase the load and reports `PRESS_HARD`. The runtime maps that to
`BRUSH_CONTACT_FORCE_LIMIT` and enters fault lockout. The soft limit is a normal
operating clamp: it is reported, it is visible in the readout, and it does not
take control away.

The mast guardrail re-bases the held axis onto the measurement, exactly as the
lead does for a released or reversed push
([runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)).
A hold that kept the applied pose ahead of the joints would be the wound-up
spring the lead decision rejects.

Hysteresis is required so a hold does not chatter: the soft mast guardrail press
limit releases a small distance below the value that engaged it (`2 N` of load
or `0.001 m` of compression). The mast guardrail keep-out check has no hysteresis; its
test is fixed geometry. Backing away is always allowed and never hysteretic. The only
memory is `MastGuardrailLatch`, cleared by `reset()`.

**Where the numbers came from.** [The measured case](manual-top-frame-drag.bug-report.md#candidate-bounds-not-a-decision)
proposed `0.005`/`0.010 m` (about `8`/`16 N` on the measured engagement) as a
starting pair. This design keeps the `0.005 m` design compression as the pass's
target, moves the limit to force, and widens the hard side to `0.012 m`/`20 N`
so the hard mast guardrail press limit can absorb the `10 ms` tick, the servo
lag, and the approach speed. A clamp that stops exactly at the soft limit would
leave no room for the servo to stop.

**What the published guidance says.** The glass-cleaning guidance does not give a
glass-fracture force, because a brush does not fracture glass at these loads. It
gives a cleaning rule: apply the solution, agitate lightly with a non-abrasive
brush, and use the minimum brush pressure that provides effective cleaning
([Vitro](https://www.vitroglazings.com/media/j3moz55w/tech_doc_144.pdf);
[NGA/GANA FB01](https://www.glass.org/sites/default/files/2023-12/FB01-00_2023_Proper_Procedures_Cleaning_Architectural_Glass_Products.pdf)).
The damage mode is scratching by trapped abrasive particles and by metal or hard
tools, not a steady normal load. Soda-lime glass has a Vickers hardness of about
`5.8 GPa`, a compressive strength of `1.3` to `2.2 GPa`, and a design bending
strength of `19` to `77 MPa`
([NGA FM05](https://www.glass.org/sites/default/files/2023-07/FM05-12_2023_Physical_Mechanical_Properties_Typical_Soda_Lime_Float_Glass.pdf)),
so `10` to `20 N` over the bed is orders of magnitude below the glass limit. A
uPVC window profile has a tensile strength of `50` to `75 MPa`
([recycled PVC study](https://www.sciencedirect.com/science/article/pii/S2773207X25000399)),
so the frame is not force-limited either; abrasion is its risk. The seal and
frame are protected mainly by the mast guardrail keep-out check and by drying
the cleaning solution, not by the normal-force limit.

That makes the force limit a cleaning and mechanism limit, not a glass-fracture
limit: the minimum press that engages the brush, below the load that drags the
mast or bottoms the tufts. A `20 N` hard mast guardrail press limit is
conservative relative to the glass. Trapped abrasive particles are a separate
hazard the mast guardrail cannot see; pre-wetting and a clean brush are the
mitigation, and they belong with the cleaning procedure. The P2 measurement is
therefore about brush stiffness and seal/frame wear, not a glass-fracture force.

## D4. The load channel is measured; a missing channel does not press

**Decided.** The mast guardrail reads a `MastGuardrailPressObservation` with a
magnitude, a `contact_normal`, a channel, and a measured-at time. The channel is
one of:

- `TUFT_FORCE`: the simulator's engaged tuft forces, summed along each tuft's
  axis. Exact in the simulator, and the channel that proves the force limit and
  the compression backstop together.
- `CONTACT_FORCE`: a direct 3-axis contact sensor at the brush mount. The primary
  real-machine channel, because it does not depend on the `5 mm` head-position
  error at `6.5 m`.
- `CARRIER_GAP`: the brush-pose carrier gap, which derives compression and then
  force from the brush stiffness. A fallback.
- `EFFORT_RESIDUAL`: the measured joint effort minus the mast no-pressure effort
  estimate at the same pose. The second fallback; `ARM-014` names the pressing
  force, and the cleaning executor already takes a no-pressure estimate per
  waypoint.

The mast guardrail does not act on a commanded gap, a modelled pose, or a
position error. A position limit is the dangerous version: a position error
either stops the brush short of the glass or lets it press through the limit,
and the measured case already carried a `50 mm` model-to-actual gap without the
tuft force following it.

A missing, stale, or invalid channel is not zero load. The mast guardrail
reports `CHANNEL_UNAVAILABLE`, holds the axes into the target pane's face, and
allows the away step; with no target pane it holds every axis. The runtime
refuses the next mast actuator command with the existing missing or stale
safety-input reason rather than letting the active operator press on an
unmeasured contact. Unobstructed motion is still allowed when the mast guardrail
keep-out volume set carries volumes and the head is outside the contact
envelope.

## D5. Reporting, warning, fault, and recovery

The mast guardrail returns a `MastGuardrailReport` with the requested and
allowed pose, the per-axis mast guardrail status, the held axes, the measured
press, the mast guardrail press limit it reached, and the named scene object. It
travels in the simulator's step snapshot, the policy observation, the manual
readout, and the session log. It is published on every applied step, `FREE`
included, so absence is never read as "not clamped". A missing report is
`UNKNOWN`, never `FREE`.

| Mast guardrail status | What the machine does | What the runtime does |
| --- | --- | --- |
| `FREE` | full accepted step | nothing |
| `KEEP_OUT` | applies the safe axis subset; tangential and away steps allowed | names the scene object and the clearance; no fault; the executing layer re-observes |
| `PRESS_SOFT` | holds the axes along `contact_normal`; tangential and away steps allowed | reports the measured press and the soft mast guardrail press limit; no fault; the active operator keeps control; the executing layer re-observes |
| `PRESS_HARD` | holds every axis that would increase the load | `BRUSH_CONTACT_FORCE_LIMIT`, halt, fault lockout |
| `CHANNEL_UNAVAILABLE` | holds the axes into the target pane's face; allows the away step; holds every axis with no target | refuses the next mast actuator command with the missing or stale safety-input reason |
| mast guardrail keep-out volume set with no volumes | holds every axis | `CHANNEL_UNAVAILABLE` with `KEEP_OUT_UNKNOWN`; refuses the next mast actuator command; never reported as safe |
| measured non-target contact | stops the stroke | `PROPERTY_CONTACT` warning; the stroke is refused, no lockout; the evaluation counts it in `critical_safety_failures` |

The report is a notification, not an acknowledgement: publishing it does not
authorize the step, and clearing it does not release the clamp.

Backing away is always allowed: a step that increases the distance from the
held volume or reduces the measured press is applied even in `PRESS_HARD` before
the fault locks the machine. Recovery after a fault is the existing fault reset
and `DISABLED` path.

A prevention clamp (`KEEP_OUT` or `PRESS_SOFT`) stops the stroke and the
executing layer re-observes at the next safe interruption point. A measured pose
already inside a mast guardrail keep-out volume's clearance is a retreat, not a
pause: the executing layer commands the escape before it re-observes, and the
stroke does not resume until the clearance is restored. The mast guardrail only
allows the escape; it does not generate it. If no escape is admissible, it holds
and reports the blocking scene objects, and the planner or human operator
resolves it by retracting the mast or moving the chassis. A tree in front of a
window that blocks the only escape or makes the window unworkable is the
workability decision's story; the mast guardrail never chooses to tolerate a
contact.

## D6. One report, every case

The mast guardrail is evaluated on every applied mast step. The actuator-command
path does not change: a mast pose command still installs a setpoint, a mast
velocity command still integrates into the applied pose, and `halt_motion` still
holds the measurement.

| Case | Actuator-command path | Mast guardrail keep-out check | Mast guardrail press limit |
| --- | --- | --- | --- |
| Human held key in mast operation | mast velocity | holds the axis entering a return | soft clamp on the into-contact axes |
| Autonomous alignment | mast pose | same | soft clamp |
| Cleaning waypoint | mast pose from the executor | same | soft clamp; the executor's press plan is inside the limit |
| Frame stroke beside a reveal | mast pose | tangential axis allowed, so the side wipe continues | soft clamp |
| Downward stroke under load | mast pose | same | soft clamp; the retraction axis is not mistaken for a press |
| Return and retraction | mast pose | away steps always allowed | away steps always allowed |
| Halt, pause, e-stop | halt | no step | holds the measurement |
| Recovery after a fault | mast velocity | away steps allowed | away steps allowed |

The extension-section sequencing already holds a lower section when the tip has
not arrived. The mast guardrail sits above that: it decides the total extension
step first, and the section split keeps its own rule. The two do not duplicate
each other.

## D7. What this design does not claim

- It does not claim the machine can see the scene objects it may not touch off
  the simulator. The mast guardrail keep-out volume set is a declared map of
  every non-target scene object; where that map comes from is the open gap in
  [runtime todo](../../docs/runtime/todo.md). Until it exists, the simulator's
  scene is the only complete set and the mast guardrail press limit is the
  off-simulator fallback.
- It does not claim the mast guardrail press limit is a compression measurement
  on the real machine. Compression is the simulator's exact channel and the
  plan's design variable; the hardware channel is the contact force, with the
  carrier gap and effort residual as fallbacks.
- It does not replace the carrier-gap limit of
  [cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  or the preload of [ADR 13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble).
  The mast guardrail is the mechanism invariant those decisions assume.
- It does not choose the final numeric limits. It proposes the pair and names
  the measurement that closes it.

## PR 1 - the specification change

Status: written and committed; the owner is reviewing the remaining decisions.
Goal: the mast guardrail has one home in the specification before any code
moves.

In scope:

- The feature documents at `docs/runtime/features/mast-guardrail/`: the outcome,
  requirements and acceptance, data models, contract, ADR, testing, architecture,
  file trees, and todo. The feature is linked from the runtime features index,
  the router table, and the file trees.
- A new decision in [runtime ADR](../../docs/runtime/ADR.md) that states the
  mechanism limit at the actuator update, the report, and the fault mapping.
- A `MastGuardrailParameters` entry in the mechanism data models with the press
  limits, the per-class mast guardrail keep-out clearances, `boom_clearance_m`,
  the hysteresis,
  and the channel source. The numbers are the owner's call.
- A section in [the MuJoCo backend document](../../docs/simulation/backend-mujoco.md)
  describing the per-tick evaluation beside the mast lead and the blocked-axis
  report.
- The cleaning decisions link to the mast guardrail instead of restating it:
  [ADR 10](../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)
  keeps the plan-side lane rule and the contact failure; [ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  and [13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)
  keep the press plan and the preload.
- Glossary entries for **guardrail**, **mast guardrail**, **navigation
  guardrail**, **mast guardrail keep-out volume**, **mast guardrail keep-out
  volume set**, **mast guardrail keep-out clearance**, and **mast guardrail
  press limit**.
- The definition of **prohibited contact** in the safety review and the policy
  qualification data model: any contact between the mast, the head, or the tips
  and a scene object outside the current target pane and its frame regions. It
  is counted in `critical_safety_failures`, so the policy qualification report
  has a code to count rather than a phrase to interpret.
- The runtime todo row shrinks to the off-simulator scene object map and the
  navigation guardrail, which this plan does not cover.

Acceptance: `uv run --locked pre-commit run --all-files` passes, the confirmed
limits and clearances are recorded in the feature documents, and
`PROPERTY_CONTACT` is a warning, not a fault.

Out of scope: code.

## PR 2 - the mast guardrail press limit

Goal: no operator can load the brush past the declared mast guardrail press
limit, in the simulator, on any mast actuator-command path.

In scope:

- `MastGuardrail`, `MastGuardrailObservation`, `MastGuardrailDecision`,
  `MastGuardrailReport`, `MastGuardrailState`, `MastGuardrailReason`,
  `MastGuardrailAxis`, and `MastGuardrailLatch` in
  `src/robot_cleaner/runtime/features/mast_guardrail/`. The mast guardrail takes
  the measured pose, the per-axis body poses, the contact load, and the mast
  guardrail keep-out volume set; it returns the pose the adapter may apply. It
  imports no simulator API, and the adapter maps `ActuatorId` to
  `MastGuardrailAxis` at the call point.
- The adapter evaluates the mast guardrail after `MastPose.advance` and before
  the servo targets are written, so a held key is clamped on the same tick.
- The load channel in the simulator is the tuft force. Before the station-load
  estimate becomes a channel, its error against that tuft force is measured: the
  brush-pose estimate already publishes the station offsets, so the inverse is a
  function over an existing structure rather than a new sensor. `EFFORT_RESIDUAL`
  stays a declared channel for the axial case and the manual path takes no hold.
- The report in `SimulationRuntimeStateSnapshot`, the policy observation, and
  the manual readout.
- The hard-limit fault mapping, the soft-limit latch, and the `reset()`.
- Tests: the manual top-frame drag on seed `801` (deepest tuft inside the hard
  backstop, extension not at its ceiling, `A` still moving the brush); the same
  hold on the lintel; an autonomous mast pose command past the limit; a downward
  stroke under load; a reversed or released hold re-basing on the measurement;
  the soft-limit release with hysteresis.

Acceptance: the seed `801` manual case and the autonomous case above both pass
headless, and the cleaning pass still seats inside the accepted compression
range.

Out of scope: the mast guardrail keep-out check geometry, the off-simulator
channel.

## PR 3 - the mast guardrail keep-out check

Goal: no mast step enters a declared non-target scene object, from any operator.

In scope:

- `MastGuardrailKeepOutVolume`, `MastGuardrailKeepOutVolumeSet`, and the named
  scene objects, with the target pane and its frame regions as the tips' only
  allowed contacts.
- The scene's collidable scene objects passed to the backend at build time; the
  mast guardrail's swept boom, head, and tip test; the axis-subset search and
  the escape objective.
- The per-axis hold, the `KEEP_OUT` report, and the `KEEP_OUT_UNKNOWN` case.
- The measured non-target contact witness, over every geom the head or a tuft
  can touch, not only the window-owned returns; `PROPERTY_CONTACT` as a warning.
- Tests: a held key into a reveal, the lintel, the house wall, a downpipe, and a
  tree at seed `801` (no contact sensor, the head stops at the clearance,
  lateral motion along the face still moves); a boom placed against a wall; an
  autonomous pose into another window; a cleaning run with zero non-target
  contact; an inside pose that retreats before re-observing.

Acceptance: the seed `801` frame run reports no non-target contact and no force
fault, the manual holds above stop without touching, the retreat starts on the
next tick, and the mast guardrail's per-tick wall time is measured and reported
beside the step cost.

Out of scope: where the off-simulator scene object map comes from; that stays in
the runtime todo.

## PR 4 - the off-simulator scene object map

Goal: the mast guardrail keep-out check is not a simulator-only claim.

In scope: the source of the non-target scene objects off the simulator (a stored
job site map or a sensor), its freshness, and its `UNKNOWN` behaviour. This is
the open item the todo already names; it is deliberately not designed here.

## Order and handoff

1. PR 1 (specification) merges first. The limits, the per-class clearances, the
   warning severity, the retreat rule, and the notification are confirmed; the
   remaining decisions do not change the mast guardrail at the actuator update.
2. PR 2 (press limit) lands before PR 3 (the mast guardrail keep-out check). The press limit is the
   measured case; the mast guardrail keep-out check is the stronger guarantee and
   needs the scene boxes passed to the backend.
3. PR 4 waits for the scene object-map decision.

The next implementing change must not:

- put the mast guardrail at the actuator update in the cleaning executor or the
  policy and call it general; the manual path is the measured defect;
- bound the mean compression; the deepest tuft is the load the target feels;
- let a hold leave the applied pose ahead of the measurement; the mast guardrail
  re-bases like the lead;
- treat a missing load channel as zero load;
- turn `KEEP_OUT` or `PRESS_SOFT` into a fault; they are normal clamps and the
  active operator keeps control;
- turn a measured non-target contact into a fault; it is a warning, the stroke
  is refused, and the machine keeps running;
- stop and re-observe while the measured pose is inside a mast guardrail
  keep-out volume's clearance; that is a retreat, not a pause;
- remove the executor's wall-return check; it remains the plan-side and credit
  rule and the witness that the mast guardrail failed.

## Confirmed decisions

- **Soft mast guardrail press limit:** `10 N` total contact force, `0.006 m`
  deepest-tuft backstop. Confirmed 2026-11-03.
- **Hard mast guardrail press limit:** `20 N` total contact force, `0.012 m`
  deepest-tuft backstop. Confirmed 2026-11-03; provisional against the P2
  brush-stiffness and seal/frame-wear measurement.
- **General-wall mast guardrail keep-out clearance:** `0.10 m` perpendicular
  from the face. Confirmed 2026-11-03; deliberately robust, not minimal.
- **Window-owned return mast guardrail keep-out clearance:** `0.010 m` at the
  face. Confirmed 2026-11-03.
- **Target pane and frame:** tips only; the rigid head keeps the carrier
  clearance and the boom keeps `boom_clearance_m` (`0.06 m`). Confirmed with the
  same decision.
- **The press release hysteresis:** the only memory, carried in
  `MastGuardrailLatch` and cleared by `reset()`; the mast guardrail keep-out
  check has no hysteresis. Confirmed 2026-11-03.
- **A measured non-target contact is the adapter's witness, and it is a
  warning:** the adapter owns the geom-to-scene-object map and records
  `PROPERTY_CONTACT` without a lockout; the mast guardrail stays predictive and
  force-based. Confirmed 2026-11-03.
- **A measured pose inside a mast guardrail keep-out volume's clearance is a
  retreat, not a pause:** the executing layer commands the escape before it
  re-observes; the mast guardrail allows the escape but does not generate it.
  Confirmed 2026-11-03.
- **Every mast guardrail decision is a notification:** it is published on every
  applied step with the requested and allowed pose; it does not authorize the
  step and clearing it does not release the clamp. Confirmed 2026-11-03.
- **Nothing rises above the highest window plus `0.30 m`.** The ceiling applies
  to the boom, the head, and the tips alike, so the target pane's exemption
  cannot lift it; the axes that lower the head stay available. A job with no
  window is `HEIGHT_UNKNOWN` with the same hold. Confirmed 2026-11-03.
- **An empty mast guardrail keep-out volume set is a no-op, and mast operation
  is not entered without an installed work area:** the keep-out check has
  nothing to test, so it applies the step and reports `KEEP_OUT_UNKNOWN`,
  never `FREE`; the press limit still runs. The mode gate lands with the
  keep-out check, because the work area has no runtime representation before
  it. Confirmed 2026-11-03.
- **The press channel is measured before it is chosen:** the station offsets
  are inverted for an equivalent tip load and checked against the simulator's
  tuft force; no measured hold is added to the manual path. Confirmed
  2026-11-03.

## Open decisions for the owner

- **Whether hand cleaning must name the pane.** With no target pane declared,
  the tips' allowed contacts are empty, the tips may touch nothing, and
  unobstructed motion is still allowed. The open part is whether a human
  operator cleaning by hand must name the pane before the mast moves.
- **The off-simulator scene object map.** This is PR 4, not a P0 blocker; the
  simulator's scene is the complete set.
- **One home for `boom_clearance_m`.** The plan's `BOOM_CLEARANCE_M` and the
  mechanism parameter are the same value. The mechanism parameter set is the
  proposed home, with the plan importing it.
