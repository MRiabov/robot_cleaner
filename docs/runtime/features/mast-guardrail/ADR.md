# Mast guardrail ADR

### 01. The mast guardrail at the actuator update limits every operator

**Decided:** the mast guardrail runs at the actuator update, inside the adapter
and the real motion controller, on every control tick. It is the same class as
the mast command lead: a fixed mechanism behaviour that shapes how much of an
accepted actuator command the mechanism executes. It does not accept or refuse
an actuator command; the runtime keeps that authority. It does not depend on the
authority label.

**Why:** a press develops between commands. A position actuator command that is
no longer refreshed still walks toward its setpoint, and a held key is a mast
velocity command with no force readout. The measured case is a manual hold that
bottomed the tuft slides at `0.030 m` and about `100 N`, with the extension at
its `80 N` ceiling. The cleaning executor never runs in that case, so an
executor-only mast guardrail is not a mast guardrail. A mast guardrail in one
operator's path would also break the rule that both operators drive the same
machine.

**Rejected:** a policy or executor mast guardrail presented as the general rule;
a per-operator limit; a mast guardrail that only refuses the actuator command
and cannot stop a setpoint already installed.

**Consequence:** the adapter calls the mast guardrail after `MastPose.advance`
and before the servo targets are written. The runtime reads the report and owns
the fault.

2026-11-03

### 02. The contact force is the mast guardrail press limit

**Decided:** the mast guardrail press limit is `10 N` soft and `20 N` hard total
contact force, with `0.006 m` and `0.012 m` deepest-tuft backstops. The force is
the working limit; the compression is the mechanism backstop. Whichever is
reached first holds. Both values are `PROVISIONAL` until the P2 brush-stiffness
and seal/frame-wear measurement.

**Why:** the published window-cleaning guidance does not give a glass-fracture
force. It says to agitate lightly with a non-abrasive brush and to use the
minimum pressure that cleans
([Vitro](https://www.vitroglazings.com/media/j3moz55w/tech_doc_144.pdf);
[NGA/GANA](https://www.glass.org/sites/default/files/2023-12/FB01-00_2023_Proper_Procedures_Cleaning_Architectural_Glass_Products.pdf)).
Soda-lime glass has a hardness around `5.8 GPa`, a compressive strength of `1.3`
to `2.2 GPa`, and a design bending strength of `19` to `77 MPa`, so `10` to
`20 N` over the bed is orders of magnitude below the glass limit. The force at a
given depth depends on the brush material, so a force limit is the portable
quantity and a compression-only limit is not.

**Rejected:** a compression-only limit, which moves with the brush; the declared
maximum `0.020 m` as the working point, which is about `32 N` and three to six
times the cleaning press; a glass-fracture number the guidance does not provide.

**Consequence:** the mast guardrail reports the force and the deepest
compression together. The compression backstop is re-derived when the brush
changes.

**The channel is direct force on the real machine.** The simulator's tuft force
is exact. The real machine's brush-pose channel has a `5 mm` head-position error
at `6.5 m`, which is the same order as the `6 mm` soft compression, so a
position-only mast guardrail press limit is not trustworthy at second-floor
reach. A commodity 3-axis contact sensor at the brush mount is the primary
real-machine channel; the carrier gap and the effort residual are fallbacks. The
position channel is still what the mast guardrail keep-out check and the stall
use, where the `0.10 m` and `0.010 m` clearances tolerate the error.

2026-11-03

### 03. The mast guardrail keep-out volumes cover every non-target scene object

**Decided:** the mast guardrail keep-out volume set covers every scene object
with collision geometry. The only exemption is for the bristle tips, and only
for the current target pane and its frame regions. The boom and the rigid head
have no exemption. The mast guardrail keep-out clearance is per class: `0.10 m`
perpendicular for a general wall, fence, vehicle, tree, or other property;
`0.010 m` at the face for a window-owned reveal, lintel, or sill; the target
follows the carrier clearance and `BOOM_CLEARANCE_M`.

**Why:** `AUT-010` already forbids prohibited contact with glass, frame, or
protected property, and cleaning ADR 10 already forbids touching a wall return.
The general rule is the same rule, applied to every mast step and every scene
object. The `0.10 m` general-wall stand-off is deliberately robust, not minimal:
approaching a general wall closer buys nothing. The `0.010 m` window-return
value is the robust value where the head must work close to the frame.

**Rejected:** limiting the mast guardrail keep-out volume set to window-owned
returns, which lets the boom touch an arbitrary wall; one global clearance,
which either makes the window unworkable or lets the general wall be approached
too closely; exempting the target for the rigid head, which would let the
carrier reach the glass.

**Consequence:** `MastGuardrailKeepOutVolume` carries `clearance_m` and
`tips_exempt`, and the measured non-target contact is a `PROPERTY_CONTACT`
warning.

2026-11-03

### 04. A held axis is re-based; an unmeasured channel never presses

**Decided:** a held axis is set to the measured joint on that tick, exactly as a
released or reversed mast command lead is re-based. A missing, stale, or invalid
load channel is `CHANNEL_UNAVAILABLE`, not zero load; the axes into the target
pane's face are held, the away step is allowed, and the runtime refuses the
next mast actuator command.

**Why:** a hold that kept the applied pose ahead of the joints would be the
wound-up spring
[runtime ADR 04](../../ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)
rejects. Treating a missing channel as zero load would let the active operator
press on an unmeasured contact, which is the failure the mast guardrail exists
to prevent.

**Rejected:** leaving the lead in place while held; a fail-open load channel.

**Consequence:** the mast guardrail has no hidden stored lead, and the
missing-channel case is a refusal rather than a quieter clamp.

2026-11-03

### 05. The mast guardrail keep-out volumes are precomputed

**Decided:** the `MastGuardrailKeepOutVolumeSet` is built when the work area is
installed, as a compact bounded list of convex volumes with a broad-phase volume
around the boom's reach. The per-tick mast guardrail tests only the volumes the
broad phase admits. It does not walk the scene graph, rebuild geometry, or query
the estimated map.

**Why:** the mechanism and safety loop runs at `100 Hz` and must not do planning
or scene queries in the step
([simulation timing](../../../simulation/simulation-loop/timing.md#hot-loop-rules)).
A mast guardrail that walked every scene object each tick would break that rule.

**Rejected:** a per-tick scene query, which is the expensive operation the hot
loop forbids.

**Consequence:** the mast guardrail keep-out volume set's build cost is paid at
installation, and the mast guardrail's per-tick cost is measured against the
step-time budget.

2026-11-03

### 06. A first-contact event is a depth probe, not a force channel

**Decided:** when the approach path is unobstructed and the ground profile is
known, the head inertial unit may capture the first contact transient as a depth
probe. The joint pose at the event seeds the pane-surface depth for the press
plan. The event is not a force measurement and not a pane-surface identity; a
contact with a non-target face is a `PROPERTY_CONTACT` warning, and the mast
guardrail press limit stays on the force channel.

**Why:** the brush-pose channel's `5 mm` head-position error at `6.5 m` is the
same order as the `6 mm` soft compression, so a camera pose is a poor pane-depth
estimate at second-floor reach. A contact event happens at the pane's face, so
the encoder pose at the event gives the depth with joint accuracy. The head
inertial unit already exists for the wobble and impact detection, so the channel
adds no new tip hardware.

**Rejected:** treating the contact event as a force reading or as proof of which
face was touched; relying on it when the approach is not clear or the ground
is unknown; using it to bound the press.

**Consequence:** `MastGuardrailContactEvent` travels in the runtime state
snapshot, the press plan uses it as a seed, and a contact event with a
non-target face is a property contact. The P2 measurement characterizes the
signature against approach speed and contact face, and decides whether the head
inertial unit alone or a brush-mounted unit is needed.

2026-11-03

### 07. Two layers forbid an approach, and the mast guardrail is the only authority

**Decided:** the mast guardrail in the plan, in the policy and the cleaning
executor, and the mast guardrail at the actuator update, both forbid an
approach. The mast guardrail in the plan is authoring: it places the working
position and the lane clear of the returns and refuses a waypoint that would
enter one. The mast guardrail at the actuator update is the invariant: it clamps
every applied step, whatever operator sent it. The mast guardrail is the single
authority and is never weakened because the plan already forbids the approach. A
clamp is reported to the executing layer, which stops the stroke and
re-observes; it is not absorbed as a settled waypoint.

**Why:** a plan cannot guard a manual hold, and a plan can rest on a stale map.
A mast guardrail in the plan that is the only rule leaves the measured defect
outside it. A mast guardrail in the plan that is treated as redundancy invites
someone to weaken the mast guardrail. The handshake is what keeps a correct mast
guardrail from turning a stroke failure into silent non-progress, and what
leaves a mast guardrail failure with a witness.

**Rejected:** one layer in the policy, which cannot see a held key; one layer in
the adapter, which spends a stroke learning what the plan could have avoided;
treating the plan as the guarantee; letting a held step look like a settled
waypoint.

**Consequence:** the executor reads the mast guardrail report and refuses the
waypoint when the mast guardrail held an axis it needed. The plan keeps its lane
clear and does not restate the mast guardrail. Every operator is told: the
policy observation and the manual readout carry the report. The notification is
not an acknowledgement. The clamp stands whether or not the active operator
reads, accepts, or rejects it, and a policy that ignores the report is not
unguarded.

The layers are not separated by rate. The cleaning executor's mast guardrail
runs on the same `100 Hz` control tick as the mast guardrail today, and the
working position and lane are planned once per window or stroke. A model-backed
policy proposal would run at its own measured cadence, whatever the
[policy architecture](../../../policy/architecture.md#fast-responsibility)
measures, and that changes neither rule. The difference is the input and the
unit of decision: a plan or a waypoint versus the applied step.

2026-11-03

### 08. The mast guardrail's only memory is the press release latch

**Decided:** the mast guardrail carries `MastGuardrailLatch`, one boolean for
the engaged soft press, and nothing else. The soft press releases at
`press_hysteresis_n` or `compression_hysteresis_m` below the bound that engaged
it. The mast guardrail keep-out check has no hysteresis. `reset()` clears the
latch at work-area install and after a fault. `evaluate` returns the same
decision for the same mast guardrail input and latch, but it is not a pure
function.

**Why:** the press measurement is noisy — the head wobbles, the servo lags, and
the real sensor drifts — so a bare mast guardrail press limit re-presses on
every dip. The design press is about `8 N`, below the `10 N` soft mast guardrail
press limit, so the release threshold costs nothing in normal operation; it only
shapes the limit. The mast guardrail keep-out check is fixed geometry, and the
hold re-bases onto the measurement, so it is stable at the limit without memory.
A deadband there would spend the clearance the mast guardrail keep-out check
exists to keep.

**Rejected:** a pure mast guardrail with no release threshold, which re-presses
on noise; a mast guardrail keep-out deadband, which weakens the clearance;
publishing the latch, which lets a consumer make the mast guardrail press limit
chatter.

**Consequence:** the contract stops claiming purity, and the only memory is
named and cleared explicitly.

2026-11-03

### 09. A measured non-target contact is the adapter's witness

**Decided:** the adapter compares its measured contacts with the same target
pane and frame regions on the same tick and records `PROPERTY_CONTACT` as a
warning for a contact with a scene object outside them. The mast guardrail does
not evaluate a measured contact; its report carries the predictive hold and the
named scene object. The geom-to-scene-object map is built with the mast
guardrail keep-out volume set.

**Why:** a measured contact is a force with no scene-object identity, and the
mast guardrail's inputs are force and geometry. Giving the mast guardrail a
per-tick contact list would add a data model and a second contact read for a
warning that cannot shape the step — the physical contact already stopped it.
The adapter already reads contacts and already owns the scene map, and
[runtime ADR 02](../../ADR.md#02-one-simulator-neutral-port-sits-under-the-authority)
puts its measured check beside the acceptance rather than replacing it.

**Rejected:** a per-tick contact list inside the mast guardrail, which
duplicates the measured read; the mast guardrail inferring the scene object from
the load direction, which is not an identity; treating the contact as a mast
guardrail keep-out hold, which hides the failure.

**Consequence:** `PROPERTY_CONTACT` is a recorded warning on the
adapter-to-runtime path, not a `RuntimeFaultCode`: the stroke is refused, the
run continues, and the evaluation counts it in `critical_safety_failures` for
`AUT-010`. `MastGuardrailState` has no `PROPERTY_CONTACT` value. The hard press
bound remains the fault, through `BRUSH_CONTACT_FORCE_LIMIT`.

2026-11-03

### 10. A step is an axis subset, and the mast guardrail tests the subset it applies

**Decided:** each axis of the applied step is full or held; there is no
fractional step. When the measured pose is clear, the mast guardrail evaluates
the eight subsets and applies the safe one with the most moving axes; ties go to
the greatest minimum clearance, then to the order `YAW`, `ELEVATION`,
`EXTENSION`. The full step is the only three-axis subset, so a clear full step
is always applied. When the measured pose is inside a mast guardrail keep-out
volume's clearance, the objective is escape: the mast guardrail applies the
admissible subset with the greatest minimum clearance, where admissible means no
volume's clearance is reduced and the minimum strictly increases. The adapter
supplies the bodies at the measured pose and after each axis alone, so the mast
guardrail needs no kinematics. The simultaneous step is covered to within the
second-order term of a `10 ms` move.

**Why:** testing each axis alone lets two axes together enter a volume that
neither enters alone, and the measured defect is one key held on one axis while
another axis moves. Holding every axis that points into the blocking face is not
safe at a corner: the allowed axes can enter a different volume. The subset
search is bounded at eight and needs no new geometry.

**Rejected:** a per-axis test that never tests the combination; a fractional
step, which adds a second decision variable without buying clearance; holding
every axis whose contribution is into the blocking face without testing the
remaining step.

**Consequence:** the mast guardrail input carries `axis_head_pose`,
`axis_tip_envelope`, and `axis_boom_sweep`; the decision carries
`minimum_clearance_m`.

2026-11-03

### 11. A violated no-touch area is a retreat, not a pause

**Decided:** a step that would enter a no-touch area is clamped; the stroke
stops and the executing layer re-observes. A measured pose that is already
inside a no-touch area is different: the executing layer commands the escape
step on the next tick, before any re-observation or stroke continuation. The
mast guardrail only allows the escape; it does not generate it. If no escape is
admissible, the mast guardrail holds and reports the blocking scene objects, and
the planner or human operator resolves it by retracting the mast or moving the
chassis.

**Why:** stopping inside a no-touch area leaves the machine in the condition the
rule exists to prevent. A pause is only safe when the measured pose is outside
every mast guardrail keep-out volume's clearance. The measured defect was a hold
that kept pressing; the retreat is the same principle applied to a pose that is
already wrong.

**Rejected:** stopping and re-observing while inside; generating an escape
through another no-touch area; letting the mast guardrail choose which no-touch
area to tolerate.

**Consequence:** the mast guardrail's objective is progress when clear and
escape when inside. The chassis half of the action guardrail follows the same
rule when it is designed. A tree in front of a window can make the only escape
blocked or the window unworkable; that is the workability decision's story, not
an exception the mast guardrail grants. The mast guardrail never chooses to
tolerate a contact.

2026-11-03

### 12. An empty volume set is a no-op, and the mode gate carries the claim

**Decided:** a mast guardrail keep-out volume set with no volumes is not an
operating condition. Mast operation is not entered without an installed work
area that carries at least one mast guardrail keep-out volume, so the empty set
is unreachable while the mast moves. If the set is lost inside the mode, the
keep-out check has nothing to test and is a no-op: the step applies as
requested, the status is `CHANNEL_UNAVAILABLE` with `KEEP_OUT_UNKNOWN`, and the
report never says `FREE`. The press limit still runs, because it needs only the
measured load and its contact normal. The runtime refuses the next mast actuator
command with the missing or stale safety-input reason and allows the away step.

**Why:** a guardrail cannot manufacture a keep-out from an empty set, and a
clamp that holds every axis when it knows nothing is a guess dressed as a bound.
The safety claim belongs to the precondition, which is where the machine decides
whether it may move at all. Keeping the press limit running in the same tick is
what stops the no-op from being a hole: the machine cannot overpress what it
touches, it can only lose the ability to avoid touching it.

**Rejected:** holding every axis when the set is empty, which leaves a raised
mast immovable; allowing unobstructed motion from a normal mode, which is the
case the volume set exists to prevent; making the mode gate a policy option.

**Consequence:** the mode gate lands with the keep-out check, because the work
area has no runtime representation before it. `MG-019` is the no-op; the
precondition is requirement 11 of
[command authorization](../command-authorization/requirements.md).

2026-11-03

### 13. The press channel is measured before it is chosen

**Decided:** the station offsets the brush-pose channel publishes are the
reduced beam's bending stations, so an equivalent transverse tip load is an
inverse of an existing estimate rather than a new sensor and rather than a hold
at each key press. That inverse becomes a press channel only after its error
against the simulator's tuft force is recorded on the acceptance cases.

**Why:** the force is the quantity the press limit bounds, and the station
offsets are the only measured quantity on the machine that the load acts
through. Inverting them keeps the signal upstream of the gearbox, the reducer
friction, and the hose, which the effort residual carries as error. It also
removes the measured hold that would otherwise make every manual key press
hesitate. The reason it is not simply adopted is that the inverse inherits the
reduced-beam mechanism description: it under-reads where a station sits at its
tube-clearance limit, and the measured top-frame case sat there.

**Rejected:** choosing the channel from its description instead of its measured
error; adding a measured hold to the manual path before the inverse is ruled
out; treating the inverse as independent of the brush-pose error bound.

**Consequence:** until the error is recorded, `EFFORT_RESIDUAL` stays a declared
channel, the manual path takes no hold, and the simulator's tuft force is the
press channel PR 2 ships. A load read from the shape also makes the second
marker per section a requirement rather than a redundancy, because one
unconstrained station hides a load component the inverse cannot see.

2026-11-03

### 14. Nothing rises above the highest window plus a margin

**Decided:** no part of the boom, the rigid head, or the bristle tips rises
above the highest window top in the job plus `0.30 m`. The check runs before
the keep-out test, because the target pane's tips-only exemption must not lift
it, and it holds the axes that raise the head while allowing the axes that
lower it.

**Why:** the volume set describes what the map knows, and the thing above a
window that hurts is often the thing the map models least well: a gutter, a roof
overhang, a soffit, the top of a downpipe run. A single scalar derived from the
job is cheap, needs no geometry, and fails safe. It is a backstop, not a bound
that the keep-out check already provides: the ceiling is a plane over the whole
work, and the volumes are objects.

**Rejected:** folding the ceiling into the volume set as a large box above the
plane, which would inherit the tips' exemption and would have to be rebuilt with
the volumes; deriving it per window, which would move it as the target changes;
letting it be lifted by a declared target pane.

**Consequence:** the mast guardrail keep-out volume set carries
`highest_window_top_m`, and the margin is a mechanism parameter. The mast path
planner reads the same two values, so a planned path cannot rise above what the
clamp would hold. A job with no window has no ceiling, and that is
`HEIGHT_UNKNOWN` with the same hold, because a job is a precondition rather than
a map that happens to be empty.

2026-11-03

## Open questions

- **The tips' allowed contacts when no target pane is declared.** With an
  installed work area and no target pane declared, the tips may touch nothing,
  unobstructed motion is allowed, and the mast guardrail reports `NO_TARGET`.
  Whether hand cleaning must name the pane, rather than only the work area that
  carries the volumes, is still the open part.
- **The off-simulator scene object map.** The source, freshness, and `UNKNOWN`
  behaviour of the non-target scene objects off the simulator. The simulator's
  scene is the complete set; this is the named gap, and it is not a P0 blocker.
- **One home for `boom_clearance_m`.** The plan defines `BOOM_CLEARANCE_M` as
  `0.06` in the cleaning feature and the mast guardrail needs the same value.
  The mechanism parameter set is the proposed home, with the plan importing it.
