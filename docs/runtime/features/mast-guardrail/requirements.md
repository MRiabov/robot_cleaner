# Mast guardrail requirements

## Outcome

No mast step touches or loads anything the machine may not. The boom and the
rigid cleaning head never enter a scene object. The bristle tips touch only the
current target pane and its frame regions. The contact force stays inside the
declared mast guardrail press limit. The result is the same whichever human or
autonomous operator sent the actuator command.

## Requirements

| ID | Requirement |
| --- | --- |
| `MG-001` | Every applied mast step is evaluated by the mast guardrail after the applied pose is advanced and before the servo target is written. |
| `MG-002` | The mast guardrail applies to the human operator and the autonomous operator identically, and to every mast pose command and mast velocity command. It does not accept or refuse an actuator command; the runtime keeps that authority. |
| `MG-003` | The mast guardrail keep-out volume set covers every scene object with collision geometry. The only exemption is for the bristle tips, and only for the current target pane and its frame regions. |
| `MG-004` | The boom and the rigid head have no exemption, not even for the target pane or its frame. |
| `MG-005` | The clearance is per scene object: `0.10 m` perpendicular for a general wall, fence, vehicle, tree, or other property; `0.010 m` at the face for a window-owned return (reveal, lintel, sill); the target is a tips-only exemption, the rigid head at `BrushParameters.minimum_carrier_clearance_m`, and the boom at `boom_clearance_m`. |
| `MG-006` | The mast guardrail press limit is a force first: `10 N` soft and `20 N` hard total contact force, with `0.006 m` and `0.012 m` deepest-tuft backstops. Both force and compression are checked, and whichever is reached first holds. The simulator reads the tuft force; the real machine reads a direct 3-axis contact force, because the brush-pose `5 mm` head-position error at `6.5 m` is the same order as the soft compression. The carrier gap and effort residual are fallbacks. The values carry a `PROVISIONAL` status until the P2 brush-stiffness and seal/frame-wear measurement. The deepest-tuft backstop is measured in the simulator only, because the bristle tips are not observable on the real machine ([brush pose](../../../hardware/brush-pose.md)); on hardware the backstop is the carrier gap and the measured effort, and the force limit is the bound. |
| `MG-007` | At the soft mast guardrail press limit the mast guardrail holds only the mast axes whose proposed step has a component along `contact_normal`. Tangential and away motion stays available, so a lateral frame stroke still slides. |
| `MG-008` | At the hard mast guardrail press limit the mast guardrail holds every axis whose step would increase the load and reports `PRESS_HARD`. The runtime maps that to `BRUSH_CONTACT_FORCE_LIMIT` and enters fault lockout. |
| `MG-009` | A missing, stale, or invalid load channel is not zero load. The mast guardrail reports `CHANNEL_UNAVAILABLE`, holds the axes whose step has a component into the target pane's face, and allows the away step; with no target pane it holds every axis. The runtime refuses the next mast actuator command with the missing or stale safety-input reason. |
| `MG-010` | A held axis is re-based onto the measurement, like a released or reversed mast command lead. A hold never leaves the applied pose ahead of the joints. |
| `MG-011` | Every mast guardrail status, held axis, measured press, mast guardrail press limit, and named scene object travels in the runtime state snapshot, the manual readout, and the session log. |
| `MG-012` | The adapter compares its measured contacts with the same target pane and frame regions on the same tick. A contact between the head or a tuft and a geom outside the target pane and its frame regions is a `PROPERTY_CONTACT` warning: the adapter records `runtime.property_contact` with the named scene object, refuses the stroke, and the run continues. It is counted in `critical_safety_failures` for `AUT-010`, but it is not a runtime fault and does not lock out. A contact that reaches the hard mast guardrail press limit is the `BRUSH_CONTACT_FORCE_LIMIT` fault. The mast guardrail does not evaluate a measured contact; it reports the predictive hold. |
| `MG-013` | With a mast guardrail keep-out volume set that carries volumes and no target pane declared, the tips' allowed contacts are empty and the tips may touch nothing. Unobstructed motion is still allowed and the mast guardrail reports `NO_TARGET`. |
| `MG-014` | The mast guardrail keep-out volume set is precomputed when the work area is installed and rebuilt when the target window changes. The per-tick mast guardrail does not walk the scene graph, rebuild geometry, or query the estimated map, and its loop is bounded by the broad phase and the eight axis subsets. Its per-tick cost is reported with the step-cost measurement. |
| `MG-015` | A measured non-target contact is recorded with the named scene object, the mast guardrail status, the measured press, and the simulation time. |
| `MG-016` | When the approach path is unobstructed and the ground profile is known, a head-inertial-unit contact event may seed the pane-surface depth for the press plan. It is a depth assist, not a safety argument: it does not identify the face, a contact with a non-target face is a `PROPERTY_CONTACT` warning, and the mast guardrail press limit stays on the force channel. The head inertial unit also supplies the head's orientation ([hardware ADR 29](../../../hardware/ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)); the contact event is a second use of the same unit, not a competing claim on it. |
| `MG-017` | For the mast guardrail keep-out check, the mast guardrail evaluates the eight axis subsets. When the measured pose is outside every mast guardrail keep-out volume's clearance, it applies the safe subset with the most moving axes; ties go to the greatest minimum clearance, then to the order `YAW`, `ELEVATION`, `EXTENSION`, and a full step outside every mast guardrail keep-out volume is always applied. When the measured pose is inside a mast guardrail keep-out volume's clearance, the objective is escape, not progress: it applies the admissible subset with the greatest minimum clearance, where admissible means no mast guardrail keep-out volume's clearance is reduced and the minimum strictly increases. Each axis is full or held; there is no fractional step. The press check holds the axes along `contact_normal` and does not search a subset. |
| `MG-018` | A measured pose inside a mast guardrail keep-out volume's clearance is an immediate retreat, not a pause: the executing layer commands the escape step on the next tick and does not re-observe or resume the stroke first. The mast guardrail only allows the escape; it does not generate it. If no subset is admissible, the mast guardrail holds and reports the blocking scene objects, and the planner or human operator resolves it by retracting the mast or moving the chassis. A step away from every mast guardrail keep-out volume is always applied. |
| `MG-019` | A mast guardrail keep-out volume set with no volumes is not an operating condition: `MAST_OPERATION` is not entered without an installed work area that carries at least one mast guardrail keep-out volume. If the set is empty inside `MAST_OPERATION`, the invariant is violated: the mast guardrail keep-out check has nothing to test and is a no-op, the step applies as requested, and the status is `CHANNEL_UNAVAILABLE` with `KEEP_OUT_UNKNOWN`, never `FREE` and never safe. The mast guardrail press limit still runs, because it needs only the measured load, so the machine cannot overpress what it touches; it can only lose the ability to avoid touching it. The runtime refuses the next mast actuator command with the missing or stale safety-input reason and allows the away step. |
| `MG-020` | A clamp that held an axis the executing layer needed is reported to that layer, which stops the stroke and re-observes. The clamp is not absorbed as a settled waypoint. |
| `MG-021` | The mast guardrail's only memory is `MastGuardrailLatch`. `reset()` clears it at work-area install and after a fault. The mast guardrail keep-out check has no hysteresis; the soft mast guardrail press limit releases below the value that engaged it. |
| `MG-023` | No part of the boom, the rigid head, or the bristle tips rises above the highest window top in the job plus `height_ceiling_margin_m`, `0.30 m`. The check runs before the keep-out test, because the target pane's tips-only exemption must not lift it, and it applies to every body the mast guardrail already evaluates. A step that would cross the ceiling holds the axes that raise the head and allows the axes that lower it, and reports `HEIGHT_CEILING`. A job with no window has no ceiling: the same hold applies with `HEIGHT_UNKNOWN`, never a free step, because the ceiling is a job precondition rather than an empty map. It is a backstop against a mast driven above the work, not a substitute for a volume: a chimney, a gutter, or a roof overhang above the highest window stays the volume set's job. |
| `MG-022` | Every mast guardrail decision is published to the active operator's policy observation no later than the next observed step, whichever operator it is, and every applied step is published, `FREE` included. The policy observation and the manual readout carry the requested and allowed pose, the status, the held axes, the reasons, the named scene object, the measured press, and the mast guardrail press limit. A missing report is `UNKNOWN`, never `FREE`. The notification is informational: the clamp stands whether or not the active operator reads or accepts it, and a policy that ignores it is not unguarded. |

## Acceptance

### A held key cannot overpress the brush

- Given the seed `801` working position at `house.window.front.centre-east`,
  with the brush on the top rail.
- When the human operator holds `W` toward the rail and then holds `A` along it.
- Then the deepest tuft stays inside the hard backstop, the total contact force
  stays inside the hard mast guardrail press limit, the extension effort never
  sits at its ceiling, `A` still moves the brush along the rail, and the readout
  names the clamp.

### A held key cannot enter a general wall

- Given the same working position and a general wall beside the approach.
- When the human operator holds a key toward the wall.
- Then the boom and the head stop at `0.10 m` perpendicular from the face, no
  contact sensor fires, `KEEP_OUT` names the general wall, and moving away
  continues.

### A held key cannot enter a window-owned return

- Given the same working position and the reveal or the lintel.
- When the human operator holds a key toward the return.
- Then the head stops at `0.010 m` from the face, no contact sensor fires, and
  a lateral move along the face still moves.

### Two axes cannot combine into a wall

- Given a pose where each of two axes alone stays clear of a volume and the two
  together would enter it.
- When the mast guardrail evaluates the combined step.
- Then the applied subset keeps the minimum clearance, the held axis is the one
  whose contribution enters, and the applied pose is a measured/applied subset.

### A touch probe seeds the pane depth at second-floor reach

- Given a second-floor window, a clear approach, the known ground, and the
  head inertial unit.
- When the brush first touches the pane.
- Then the contact event records the joint pose and the derived pane depth, the
  press uses the force channel, and the depth is used to seed the press plan.
- And a contact with a frame, a reveal, or another scene object first is a
  `PROPERTY_CONTACT` warning, not a pane-depth seed.

### A cleaning pass stays inside the mast guardrail

- Given a `WORKABLE` window face and its planned frame and glass strokes.
- When the executor runs the pass.
- Then no stroke touches a wall return or any other non-target scene object, the
  press holds inside the accepted compression range, and the mast guardrail
  reports no hard mast guardrail press limit and no property contact.

### A clamp stops the stroke instead of settling it

- Given a cleaning waypoint whose step the mast guardrail keep-out holds.
- When the executor reads the mast guardrail report.
- Then the stroke stops and the executor re-observes, the waypoint is refused
  rather than reported settled, and the clamp is in the cleaning result.

### A hard mast guardrail press limit is a fault, a soft one is a clamp

- Given a load channel and a mast step that would increase the load past the
  hard mast guardrail press limit.
- When the mast guardrail evaluates the step.
- Then the axis holds, `PRESS_HARD` is reported, and the runtime raises
  `BRUSH_CONTACT_FORCE_LIMIT` and enters fault lockout.
- And a step that reaches only the soft mast guardrail press limit holds the
  toward component, reports `PRESS_SOFT`, leaves the active operator in control,
  and allows the away step.

### The soft mast guardrail press limit releases below the engaged value

- Given an engaged soft press and a measured load that falls inside the release
  threshold.
- When the mast guardrail evaluates a step toward the contact.
- Then the axis stays held.
- And when the load falls below the release threshold, the toward step is
  allowed again.

### A missing load channel does not press

- Given a missing, stale, or invalid load channel and a step toward a contact.
- When the mast guardrail evaluates the step.
- Then the step into the pane is held, the away step is allowed,
  `CHANNEL_UNAVAILABLE` is reported, and the runtime refuses the next mast
  actuator command with the missing or stale safety-input reason.

### An empty mast guardrail keep-out volume set is a no-op and never safe

- Given `MAST_OPERATION` entered with an installed work area, and its
  `MastGuardrailKeepOutVolumeSet` lost while the mast is operated.
- When the human operator holds a mast key.
- Then the step applies as requested, `CHANNEL_UNAVAILABLE` with
  `KEEP_OUT_UNKNOWN` is reported, the press limit still clamps an overpress, and
  the set is never reported as `FREE` or clear.
- And given `MAST_OPERATION` requested with no installed work area, the
  transition is refused with `MAST_PRECONDITIONS_NOT_MET` before any actuator
  command is accepted.

### Every operator is told it was guardrailed

- Given a clamped step under the autonomous operator and under the human
  operator.
- When the step is applied.
- Then the policy observation and the manual readout carry the requested and
  allowed pose, the mast guardrail status, the held axes, the named scene
  object, the measured press, and the bound.
- And an unclamped step carries `FREE`, a missing report reads `UNKNOWN`, and
  clearing or ignoring the report does not release the clamp.

### An accidental entry retreats before it re-observes

- Given a measured pose inside a scene object's clearance.
- When the mast guardrail evaluates the next step.
- Then only the admissible escape subset is applied, no volume's clearance is
  reduced, and the executing layer commands the escape before it re-observes or
  resumes the stroke.
- And when no admissible subset exists, every axis holds and the blocking scene
  objects are reported.

### The same mast guardrail answers both operators

- Given the same measured pose and the same proposed step.
- When the human operator's mast velocity command and the autonomous operator's
  mast pose command are each evaluated.
- Then the mast guardrail returns the same held axes and the same applied pose,
  and only the authority label differs.

## Out of scope

- Chassis drive. The other half of the action guardrail in
  [runtime todo](../../todo.md) is not this feature.
- The source of the property map off the simulator. The simulator's scene is the
  complete mast guardrail keep-out check; the off-simulator map is a named gap.
- The brush material's stiffness and the glass, seal, and frame damage limits.
  They are the P2 measurement that replaces the `PROVISIONAL` press values.
- Water, cleaning chemistry, and the pre-wash rule that keeps abrasive particles
  off the glass. The mast guardrail cannot see a trapped particle.
- The planner's lane placement and pane-coverage credit. The cleaning feature
  keeps those; the mast guardrail is the last line.
