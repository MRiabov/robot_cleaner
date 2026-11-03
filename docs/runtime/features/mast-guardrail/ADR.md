# Mast guardrail ADR

### 01. The guardrail is a mechanism limit below every operator

**Decided:** the guard runs at the actuator update, inside the adapter and the
real motion controller, on every control tick. It is the same class as the mast
command lead: a fixed mechanism behaviour that shapes how much of an accepted
actuator command the mechanism executes. It does not accept or refuse an
actuator command; the runtime keeps that authority. It does not depend on the
authority label.

**Why:** a press develops between commands. A position actuator command that is
no longer refreshed still walks toward its setpoint, and a held key is a mast
velocity command with no force readout. The measured case is a manual hold that
bottomed the tuft slides at `0.030 m` and about `100 N`, with the extension at
its `80 N` ceiling. The cleaning executor never runs in that case, so an
executor-only guard is not a guard. A guard in one operator's path would also
break the rule that both operators drive the same machine.

**Rejected:** a policy or executor guard presented as the general rule; a
per-operator limit; a guard that only refuses the actuator command and cannot
stop a setpoint already installed.

**Consequence:** the adapter calls the guard after `MastPose.advance` and before
the servo targets are written. The runtime reads the report and owns the fault.

2026-11-03

### 02. The contact force is the bound; the deepest tuft is the backstop

**Decided:** the press bound is `10 N` soft and `20 N` hard total contact force,
with `0.006 m` and `0.012 m` deepest-tuft backstops. The force is the working
limit; the compression is the mechanism backstop. Whichever is reached first
holds. Both values are `PROVISIONAL` until the P2 brush-stiffness and
seal/frame-wear measurement.

**Why:** the published window-cleaning guidance does not give a glass-fracture
force. It says to agitate lightly with a non-abrasive brush and to use the
minimum pressure that cleans
([Vitro](https://www.vitroglazings.com/media/j3moz55w/tech_doc_144.pdf);
[NGA/GANA](https://www.glass.org/sites/default/files/2023-12/FB01-00_2023_Proper_Procedures_Cleaning_Architectural_Glass_Products.pdf)).
Soda-lime glass has a hardness around `5.8 GPa`, a compressive strength of
`1.3` to `2.2 GPa`, and a design bending strength of `19` to `77 MPa`, so
`10` to `20 N` over the bed is orders of magnitude below the glass limit. The
force at a given depth depends on the brush material, so a force bound is the
portable quantity and a compression-only bound is not.

**Rejected:** a compression-only bound, which moves with the brush; the declared
maximum `0.020 m` as the working point, which is about `32 N` and three to six
times the cleaning press; a glass-fracture number the guidance does not provide.

**Consequence:** the guard reports the force and the deepest compression
together. The compression backstop is re-derived when the brush changes.

**The channel is direct force on the real machine.** The simulator's tuft force
is exact. The real machine's brush-pose channel has a `5 mm` head-position error
at `6.5 m`, which is the same order as the `6 mm` soft compression, so a
position-only press bound is not trustworthy at second-floor reach. A commodity
3-axis contact sensor at the brush mount is the primary real-machine channel;
the carrier gap and the effort residual are fallbacks. The position channel is
still what the keep-out and the stall use, where the `0.10 m` and `0.010 m`
clearances tolerate the error.

2026-11-03

### 03. The keep-out is every non-target scene object, with per-class clearance

**Decided:** the keep-out set is every scene object with collision geometry. The
only exemption is for the bristle tips, and only for the current target pane and
its frame regions. The boom and the rigid head have no exemption. The clearance
is per class: `0.10 m` perpendicular for a general wall, fence, vehicle, tree,
or other property; `0.010 m` at the face for a window-owned reveal, lintel, or
sill; the target follows the carrier clearance and `BOOM_CLEARANCE_M`.

**Why:** `AUT-010` already forbids prohibited contact with glass, frame, or
protected property, and cleaning ADR 10 already forbids touching a wall return.
The general rule is the same rule, applied to every mast step and every scene
object. The `0.10 m` general-wall stand-off is deliberately robust, not minimal:
approaching a general wall closer buys nothing. The `0.010 m` window-return
value is the robust value where the head must work close to the frame.

**Rejected:** limiting the set to window-owned returns, which lets the boom
touch an arbitrary wall; one global clearance, which either makes the window
unworkable or lets the general wall be approached too closely; exempting the
target for the rigid head, which would let the carrier reach the glass.

**Consequence:** `MastKeepOutVolume` carries `clearance_m` and `tips_exempt`,
and the measured non-target contact is a `PROPERTY_CONTACT` warning.

2026-11-03

### 04. The guard re-bases a held axis and never presses on an unmeasured channel

**Decided:** a held axis is set to the measured joint on that tick, exactly as a
released or reversed mast command lead is re-based. A missing, stale, or invalid
load channel is `CHANNEL_UNAVAILABLE`, not zero load; the axes into the target
pane's face are held, the away step is allowed, and the runtime refuses the
next mast actuator command.

**Why:** a hold that kept the applied pose ahead of the joints would be the
wound-up spring
[runtime ADR 04](../../ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)
rejects. Treating a missing channel as zero load would let the active operator
press on an unmeasured contact, which is the failure the guard exists to
prevent.

**Rejected:** leaving the lead in place while held; a fail-open load channel.

**Consequence:** the guard has no hidden stored lead, and the missing-channel
case is a refusal rather than a quieter clamp.

2026-11-03

### 05. The keep-out set is precomputed and the step never walks the scene

**Decided:** the `MastKeepOutSet` is built when the work area is installed, as a
compact bounded list of convex volumes with a broad-phase volume around the
boom's reach. The per-tick guard tests only the volumes the broad phase admits.
It does not walk the scene graph, rebuild geometry, or query the estimated map.

**Why:** the mechanism and safety loop runs at `100 Hz` and must not do planning
or scene queries in the step
([simulation timing](../../../simulation/simulation-loop/timing.md#hot-loop-rules)).
A guard that walked every scene object each tick would break that rule.

**Rejected:** a per-tick scene query, which is the expensive operation the hot
loop forbids.

**Consequence:** the set's build cost is paid at installation, and the guard's
per-tick cost is measured against the step-time budget.

2026-11-03

### 06. A first-contact event is a depth probe, not a force channel

**Decided:** when the approach is clear and the ground is known, the head
inertial unit may capture the first contact transient as a depth probe. The
joint pose at the event seeds the pane-surface depth for the press plan. The
event is not a force measurement and not a pane-surface identity; a contact with
a non-target face is a `PROPERTY_CONTACT` warning, and the press bound stays on
the force channel.

**Why:** the brush-pose channel's `5 mm` head-position error at `6.5 m` is the
same order as the `6 mm` soft compression, so a camera pose is a poor pane-depth
estimate at second-floor reach. A contact event happens at the pane's face, so
the encoder pose at the event gives the depth with joint accuracy. The head
inertial unit already exists for the wobble and impact detection, so the channel
adds no new tip hardware.

**Rejected:** treating the contact event as a force reading or as proof of which
face was touched; relying on it when the approach is not clear or the ground
is unknown; using it to bound the press.

**Consequence:** `MastContactEvent` travels in the runtime state snapshot, the
press plan uses it as a seed, and a contact event with a non-target face is a
property contact. The P2 measurement characterizes the signature against
approach speed and contact face, and decides whether the head inertial unit
alone or a brush-mounted unit is needed.

2026-11-03

### 07. Two layers forbid an approach, and the guard is the only authority

**Decided:** the plan-side rule in the policy and the cleaning executor, and the
mechanism guard, both forbid an approach. The plan-side rule is authoring: it
places the working position and the lane clear of the returns and refuses a
waypoint that would enter one. The guard is the invariant: it clamps every
applied step, whatever operator sent it. The guard is the single authority and
is never weakened because the plan already forbids the approach. A clamp is
reported to the executing layer, which stops the stroke and re-observes; it is
not absorbed as a settled waypoint.

**Why:** a plan cannot guard a manual hold, and a plan can rest on a stale map.
A plan-side rule that is the only rule leaves the measured defect outside it. A
plan-side rule that is treated as redundancy invites someone to weaken the
guard. The handshake is what keeps a correct guard from turning a stroke failure
into silent non-progress, and what leaves a guard failure with a witness.

**Rejected:** one layer in the policy, which cannot see a held key; one layer in
the adapter, which spends a stroke learning what the plan could have avoided;
treating the plan as the guarantee; letting a held step look like a settled
waypoint.

**Consequence:** the executor reads the guard report and refuses the waypoint
when the guard held an axis it needed. The plan keeps its lane clear and does
not restate the guard. Every operator is told: the policy observation and the
manual readout carry the report. The notification is not an acknowledgement. The
clamp stands whether or not the active operator reads, accepts, or rejects it,
and a policy that ignores the report is not unguarded.

The layers are not separated by rate. The cleaning executor's plan-side rule
runs on the same `100 Hz` control tick as the guard today, and the working
position and lane are planned once per window or stroke. A model-backed policy
proposal would run at its own measured cadence, whatever the
[policy architecture](../../../policy/architecture.md#fast-responsibility)
measures, and that changes neither rule. The difference is the input and the
unit of decision: a plan or a waypoint versus the applied step.

2026-11-03

### 08. The guard's only memory is the press release latch

**Decided:** the guard carries `MastGuardLatch`, one boolean for the engaged
soft press, and nothing else. The soft press releases at `press_hysteresis_n` or
`compression_hysteresis_m` below the bound that engaged it. The keep-out has no
hysteresis. `reset()` clears the latch at work-area install and after a fault.
`evaluate` returns the same decision for the same guard input and latch, but it
is not a pure function.

**Why:** the press measurement is noisy — the head wobbles, the servo lags, and
the real sensor drifts — so a bare bound re-presses on every dip. The design
press is about `8 N`, below the `10 N` soft bound, so the release threshold
costs nothing in normal operation; it only shapes the limit. The keep-out is
fixed geometry, and the hold re-bases onto the measurement, so it is stable at
the bound without memory. A deadband there would spend the clearance the
keep-out exists to keep.

**Rejected:** a pure guard with no release threshold, which re-presses on noise;
a keep-out deadband, which weakens the clearance; publishing the latch, which
lets a consumer make the bound chatter.

**Consequence:** the contract stops claiming purity, and the only memory is
named and cleared explicitly.

2026-11-03

### 09. A measured non-target contact is the adapter's witness

**Decided:** the adapter compares its measured contacts with the same allow-list
on the same tick and records `PROPERTY_CONTACT` as a warning for a contact with
a scene object outside it. The guard does not evaluate a measured contact; its
report carries the predictive hold and the named scene object. The
geom-to-scene-object map is built with the keep-out set.

**Why:** a measured contact is a force with no scene-object identity, and the
guard's inputs are force and geometry. Giving the guard a per-tick contact list
would add a data model and a second contact read for a warning that cannot shape
the step — the physical contact already stopped it. The adapter already reads
contacts and already owns the scene map, and
[runtime ADR 02](../../ADR.md#02-one-simulator-neutral-port-sits-under-the-authority)
puts its measured check beside the acceptance rather than replacing it.

**Rejected:** a per-tick contact list inside the guard, which duplicates the
measured read; the guard inferring the scene object from the load direction,
which is not an identity; treating the contact as a keep-out hold, which hides
the failure.

**Consequence:** `PROPERTY_CONTACT` is a recorded warning on the
adapter-to-runtime path, not a `RuntimeFaultCode`: the stroke is refused, the
run continues, and the evaluation counts it in `critical_safety_failures` for
`AUT-010`. `MastGuardState` has no `PROPERTY_CONTACT` value. The hard press
bound remains the fault, through `BRUSH_CONTACT_FORCE_LIMIT`.

2026-11-03

### 10. A step is an axis subset, and the guard tests the subset it applies

**Decided:** each axis of the applied step is full or held; there is no
fractional step. When the measured pose is clear, the guard evaluates the eight
subsets and applies the safe one with the most moving axes; ties go to the
greatest minimum clearance, then to the order `YAW`, `ELEVATION`, `EXTENSION`.
The full step is the only three-axis subset, so a clear full step is always
applied. When the measured pose is inside a clearance, the objective is escape:
the guard applies the admissible subset with the greatest minimum clearance,
where admissible means no volume's clearance is reduced and the minimum strictly
increases. The adapter supplies the bodies at the measured pose and after each
axis alone, so the guard needs no kinematics. The simultaneous step is covered
to within the second-order term of a `10 ms` move.

**Why:** testing each axis alone lets two axes together enter a volume that
neither enters alone, and the measured defect is one key held on one axis while
another axis moves. Holding every axis that points into the blocking face is not
safe at a corner: the allowed axes can enter a different volume. The subset
search is bounded at eight and needs no new geometry.

**Rejected:** a per-axis test that never tests the combination; a fractional
step, which adds a second decision variable without buying clearance; holding
every axis whose contribution is into the blocking face without testing the
remaining step.

**Consequence:** the guard input carries `axis_head_pose`,
`axis_tip_envelope`, and `axis_boom_sweep`; the decision carries
`minimum_clearance_m`.

2026-11-03

### 11. A violated no-touch area is a retreat, not a pause

**Decided:** a step that would enter a no-touch area is clamped; the stroke
stops and the executing layer re-observes. A measured pose that is already
inside a no-touch area is different: the executing layer commands the escape
step on the next tick, before any re-observation or stroke continuation. The
guard only allows the escape; it does not generate it. If no escape is
admissible, the guard holds and reports the blocking scene objects, and the
planner or human operator resolves it by retracting the mast or moving the
chassis.

**Why:** stopping inside a no-touch area leaves the machine in the condition the
rule exists to prevent. A pause is only safe when the pose is already clear. The
measured defect was a hold that kept pressing; the retreat is the same principle
applied to a pose that is already wrong.

**Rejected:** stopping and re-observing while inside; generating an escape
through another no-touch area; letting the guard choose which no-touch area to
tolerate.

**Consequence:** the guard's objective is progress when clear and escape when
inside. The chassis half of the action guard follows the same rule when it is
designed. A tree in front of a window can make the only escape blocked or the
window unworkable; that is the workability decision's story, not an exception
the guard grants. The guard never chooses to tolerate a contact.

2026-11-03

## Open questions

- **The mast no-pressure effort estimate on the real machine.** The estimate is
  the joint effort the mast would need at the same pose with no cleaning
  pressure. A measured hold at the start of each push, as the cleaning executor
  already takes, with a mechanism-derived gravity and hose term as the fallback,
  is the proposed answer. A purely mechanism-derived estimate is the
  alternative. The choice changes whether the guard can run on hardware before
  the brush-pose channel is available.
- **The allow-list when no target pane is declared.** The safe default is an
  empty allow-list: the tips may touch nothing, unobstructed motion is allowed,
  and the guard reports `NO_TARGET`. Whether hand cleaning must name the pane
  before the mast moves is the open part.
- **The off-simulator scene object map.** The source, freshness, and `UNKNOWN`
  behaviour of the non-target scene objects off the simulator. The simulator's
  scene is the complete set; this is the named gap, and it is not a P0 blocker.
- **One home for `boom_clearance_m`.** The plan defines `BOOM_CLEARANCE_M` as
  `0.06` in the cleaning feature and the guard needs the same value. The
  mechanism parameter set is the proposed home, with the plan importing it.
