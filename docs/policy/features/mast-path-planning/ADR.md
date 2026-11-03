# Mast path planning ADR

### 01. The mast's route is planned on the estimated map

**Decided:** a mast move between two poses is a path search on the estimated map
before any pose is commanded. The planner takes the measured pose and the target
pose and returns a sequence of poses whose bodies stay outside every volume's
clearance, or it refuses.

**Why:** the applied pose ramps in joint space, so commanding one point makes
the brush sweep everything between its pose and that point. On seed `801` the
arc from the start pose to the top rail crossed the lintel, which stands
`0.25 m` proud of the frame, and the wall-return witness refused all `42`
strokes before the first one began. A constant "cleaning start pose" had been
standing in for the missing search; it kept the first actuator command short
enough to usually miss, and it failed here. Checking a guessed arc afterwards is
a test of the guess, not a plan.

**Rejected:** a better constant; a direct arc checked against the map and a
retract leg only when it is blocked, which keeps the guess as the primary
decision; planning on the frame geometry alone, which is the cleaning feature's
plan-side rule and not the whole map.

**Consequence:** the executor asks for a path and executes it; it no longer
chooses an entry pose. The wall-return contact stops being the way the pass
starts and becomes the witness that the planner or the map was wrong.

2026-11-03

### 02. The planner consumes the mast guardrail keep-out volume set

**Decided:** the planner reads `MastGuardrailKeepOutVolumeSet`, including the
clearance each volume carries. It builds no volume, no clearance, and no
scene-object name of its own.

**Why:** two independent copies of the clearance rules would let the plan and
the per-tick clamp disagree about the same wall, and the machine would be
planned through a volume the clamp then refuses, or the reverse. One set with
two readers makes a disagreement a map-versus-measurement fault, which is what
the `PROPERTY_CONTACT` witness already names.

**Rejected:** a planner-side copy of the clearances, even generated from the
same table; a planner that reads the raw scene instead of the set.

**Consequence:** the volume set is built before the plan, from the estimated
map, and rebuilt when the target window changes. The broad phase that keeps the
per-tick clamp cheap is the same one the search uses.

2026-11-03

### 03. The search runs on the mast's three axes

**Decided:** the search space is `yaw`, `elevation`, and `extension` at a
declared resolution, with lazy collision checks against the volume set and a
broad phase that admits only the volumes inside the boom's reach. Cost is the
joint-space length of the move.

**Why:** those three axes are the mechanism. A search in Cartesian space would
still have to solve them, and the joint space is small: the three axes are
bounded, and the batched forward kinematics already answers a layer of poses in
one call. Joint-space cost is what the servos actually spend, so the cheapest
path is the one the machine can follow soonest, and the extension axis is
weighted by the same travel it has.

**Rejected:** a straight line in Cartesian space, which is the defect; a
sampling planner whose success depends on the sample draw; an optimisation with
no completeness claim.

**Consequence:** the resolution is a declared parameter, and a goal that fails
at it is refused with `NO_PATH`. The grid is not materialised: the search keeps
the open set only. Poses are `numpy` arrays, so a layer of the search is one
array operation rather than one tuple per cell
([general-architecture ADR 09](../../../general-architecture/ADR.md#09-numerical-work-runs-on-numpy-arrays)).

2026-11-03

### 04. The retreat is a mast path with a clearance objective

**Decided:** when the measured pose is inside a volume's clearance, the caller
asks for a retreat. The first leg strictly increases the minimum clearance, and
no later pose reduces it below the pose before it.

**Why:** the mast guardrail's requirement `MG-018` says a violated clearance is
an immediate retreat, not a pause, and that the guardrail allows the escape but
does not generate it. Generating it is this feature's job. A retreat that dipped
back into a volume on its way out would be the pause the rule exists to forbid.

**Rejected:** a single away step repeated until clear, which has no goal and no
completeness; letting the mast guardrail synthesise the escape.

**Consequence:** the same search serves both, with the objective swapped, and
the plan view can draw either.

2026-11-03

### 05. Divergence re-plans from the measurement

**Decided:** when the executed path and the measured machine disagree, whether
because a mast guardrail clamp held an axis or because a measured contact moved
the head, the caller asks again from the measured pose. A stale path is never
resumed.

**Why:** a path is a prediction of where the mast will be, and the mast
guardrail exists because that prediction can be wrong. Resuming a path after the
machine left it commands a move whose clearance was never checked from the
machine's actual pose.

**Rejected:** continuing the path from the tick it was interrupted at; treating
a clamp as a tracking error to be absorbed.

**Consequence:** the executor holds the path together with the pose it was
planned from, and compares that pose with the measurement before each leg.

2026-11-03

### 06. The planner publishes poses, not commands

**Decided:** the result is an ordered sequence of mast poses with their
clearances. No velocity, no actuator command, no timing beyond the order.

**Why:** the runtime keeps the authority to accept or refuse actuator commands,
and the adapter owns the tick and the servo write. A planner that emitted
commands would be a second authority inside the policy.

**Rejected:** returning a velocity profile; returning ticks or durations.

**Consequence:** the executor installs each pose as a mast pose actuator command
and lets the adapter ramp it, exactly as it does for a waypoint.

2026-11-03

## Open questions

- **The search resolution and the cost bound.** The resolution has to be fine
  enough that a `0.010 m` clearance is not skipped and coarse enough that a
  request finishes inside a tick budget's worth of wall time. The first
  measurement is the seed `801` approach; the numbers are set from it rather
  than guessed here.
- **Whether the approach leg is drawn before or after execution.** The run
  records it either way; the question is what the plan view shows while the
  machine is still stowed.
