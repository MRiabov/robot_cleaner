# Mast guardrail architecture

## Context

The guard sits between the pose the adapter proposes for a mast step and the
servo targets it writes. It has four inputs: the measured joints, the proposed
pose and the body poses each axis contributes, the precomputed keep-out set, and
the measured contact load. It has one output: the pose the adapter may apply,
plus a report of what it held and why.

### The layers that forbid an approach

Two layers forbid an approach, from different inputs and for different reasons.
They are not separated by rate: the cleaning executor's plan-side rule and the
guard both run on the `100 Hz` control tick today, and the working position and
lane are planned once per window or stroke. A model-backed policy proposal would
run at its own measured cadence, and that changes neither rule. The difference
is the input and the unit of decision: a plan or a waypoint versus the applied
step.

| Layer | Owns | Sees a held key |
| --- | --- | --- |
| The plan-side rule in the policy and the cleaning executor | authoring. It places the working position and the lane clear of the returns and refuses a waypoint that would enter one, so a stroke does not spend itself against the guard. | no |
| The mechanism guard | the invariant. Every applied mast step is clamped against the keep-out and the press bound, whatever operator sent the actuator command. | yes |

The plan-side rule is not a second guarantee. A plan cannot guard a manual hold,
and a plan can rest on a stale map. The guard is the single authority; the
plan-side rule exists so the machine does not spend a stroke learning what the
guard would refuse. The guard is never weakened because "the plan already
forbids it".

The clamp goes back up. When the guard holds an axis the executing layer asked
for, that layer stops the stroke and re-observes; it does not treat the stopped
joints as a settled waypoint. The one exception is a measured pose already
inside a clearance: that is a retreat, not a pause, so the executing layer
commands the escape before it re-observes. Without that, a stale map becomes
silent non-progress, and a guard failure has no witness.

The guard does not plan. The cleaning executor and the policy own where the mast
should go; the guard owns how much of that step the machine may actually make
when a non-target scene object or a contact is in the way.

It has no approach, contact, or retreat phase and no waypoint of its own. Those
belong to the planner and the executor, which decide when to approach and when
to retreat. The guard evaluates the step, because the step is the only thing
that can contact: a waypoint can be far away and harmless, and a manual held key
has no waypoint at all.

## Flow

1. The adapter advances the applied pose from the accepted actuator command
   (`MastPose.advance`).
2. The adapter measures the joints and the contact load, and builds the body
   poses at the measured pose and after each axis alone. It reads the
   precomputed `MastKeepOutSet`.
3. The guard checks the keep-out first. It sweeps the boom capsules, the head
   box, and the tip envelope over each of the eight axis subsets and tests them
   against the volumes, with each volume's own clearance. It applies the safe
   subset with the most moving axes; ties go to the greatest minimum clearance,
   then to the order `YAW`, `ELEVATION`, `EXTENSION`. The full step is the only
   three-axis subset, so a clear full step is always applied. A step that moves
   one axis at a time is exact; the simultaneous step is covered to within the
   second-order term of a `10 ms` move. When the measured pose is already inside
   a clearance, the objective is escape, not progress: the guard applies the
   admissible subset with the greatest minimum clearance, and the executing
   layer commands it on the next tick before re-observing or resuming the
   stroke. If no admissible subset exists, every axis holds.
   Before the press, when the approach is clear and the ground is known,
   the head inertial unit may capture the first contact event. The joint pose at
   that event seeds the pane-surface depth for the press plan. The event is a
   coarse depth probe: it does not identify the face and it does not bound
   the press.
4. The guard checks the press second, only for the axes the keep-out did not
   hold. It compares the measured force and deepest compression with the soft
   and hard bounds. At the soft bound it holds the axes whose step has a
   component along `contact_normal`; at the hard bound it holds every axis that
   would increase the load and reports `PRESS_HARD`. The soft hold releases
   below the bound that engaged it by the declared hysteresis, so measurement
   noise does not re-press. An invalid load channel holds the axes into the
   target pane's face and allows the away step; with no target pane it holds
   every axis.
5. A held axis is set to the measured joint. The adapter writes the allowed
   pose, and the report travels in the simulator's step snapshot, the policy
   observation, the manual readout, and the session log. It carries the
   requested pose and the allowed pose, so a consumer sees the reduction itself,
   not only that something was held. It is published every step, `FREE`
   included. The report is a notification: it does not authorize the step, and
   clearing it does not release the clamp.
6. The runtime maps `PRESS_HARD` to `BRUSH_CONTACT_FORCE_LIMIT`. The adapter's
   measured contact map records `runtime.property_contact` when a measured
   contact names a scene object outside the allow-list; the stroke is refused
   and the run continues, without a lockout. `KEEP_OUT` and `PRESS_SOFT` are
   normal clamps: they do not take control away, and they are reported to the
   executing layer so the stroke stops instead of settling.

## Failure behaviour

| Situation | What the guard does | What the runtime does |
| --- | --- | --- |
| A step would enter a volume | applies the safe axis subset and reports `KEEP_OUT` | names the scene object and the clearance; no fault; the executing layer re-observes |
| The measured pose is already inside a clearance | applies the admissible escape subset; holds if none exists; reports `KEEP_OUT` | names the blocking scene objects; the executing layer retreats before re-observing; no fault |
| The force reaches the soft bound | holds the axes along `contact_normal`, reports `PRESS_SOFT` | reports the load and the bound; the active operator keeps control; the executing layer re-observes |
| The force reaches the hard bound | holds every axis that increases the load, reports `PRESS_HARD` | `BRUSH_CONTACT_FORCE_LIMIT`, halt, fault lockout |
| The load channel is missing, stale, or invalid | holds the axes into the target pane's face, allows the away step; holds every axis with no target, reports `CHANNEL_UNAVAILABLE` | refuses the next mast actuator command with the missing or stale safety-input reason |
| The keep-out set is empty | holds every axis, reports `CHANNEL_UNAVAILABLE` with `KEEP_OUT_UNKNOWN` | refuses the next mast actuator command; the set is never clear |
| The adapter measures a head or tuft contact outside the allow-list | the contact already stopped the step; the guard reports its last clamp | records `runtime.property_contact` with the named scene object; the stroke is refused, no lockout; the evaluation counts it |
| The target pane and frame are the only exemption | the tips may touch them; the boom and head still may not | normal operation |
| No target pane is declared and the keep-out set is known | the tips may touch nothing; unobstructed motion is allowed | reports `NO_TARGET` |
| A first-contact event lands on a non-target face | stops the step and does not seed the pane depth | records `runtime.property_contact`; the stroke is refused, no lockout |
