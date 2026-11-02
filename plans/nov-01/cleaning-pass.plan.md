# Deterministic cleaning pass plan

Status (2026-11-01): in flight on `implement-proper-deterministic-cleaning`. The
branch does not succeed at zero strokes and it does not succeed at 38. It
produces strokes that are credited for the wrong reason: scattered incidental
contact on glass, joined wherever two samples happen to be close, counted as if
the planned stroke had run.

**Execution status:** tracked in
[the specification-to-code checklist](spec-to-code-checklist.md). Read it before
this plan: it separates the decisions that have code from the ones that are
still specification only, and it lists the places where a document currently
claims more than the tree contains. As of 2026-11-02 there is no rung-0 result;
the stored artifact predates the convex bed and the reach envelope.

```
Working position: stand-off +0.40 m, reachable floor 0.141 m, reachable glass 0.901
Planned 38 strokes, planned pane coverage 0.901
RuntimeError: ACTUATOR_COMMAND_EXCEEDS_MECHANISM
```

## Context and decisions

- Step 8 is closed by a recorded pass, not by a plan and not by a test.
  [The build order](../../docs/development-plan.md#the-build-order) and
  [cleaning manual verification](../../docs/policy/features/cleaning/manual-verification.md)
  both say so, and no case there has ever been accepted.
- The July failure is still the shape of the problem: the attempt reached
  contact without sweeping the pane, and reported a contact fault instead of a
  result ([abandoned pull request triage](../oct-29/abandoned-pr-triage-2026-07.md)).
- **The July numbers are claims, not observations.** That attempt reported `37`
  of `37` strokes and `0.827` pane coverage, and its recording shows about half
  the window, biased to one side. So the failure was not only the motion: the
  measurement agreed with the plan and disagreed with the video, and the number
  was believed. The evaluator now recomputes pane coverage from the tuft poses in the
  episode trace and invalidates an attempt whose claim and measurement disagree
  ([evaluation architecture](../../docs/evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- **Decision: succeed on a forward window, not on a perfect sequence.** A stroke
  may be attempted anywhere in the next five uncompleted strokes. Order is not
  strict; running away from a hole is what is not allowed.
- **Decision: stop optimizing the whole window at once.** Succeed at two strokes
  before four, at four before ten, at ten before the window.
- **Decision: the reward below is a capability proxy for the agent doing the
  work, not a product measure.** It exists so an agent can tell progress from
  noise while building the pass. It never replaces the step-8 acceptance, which
  stays a recorded window and an owner verdict.

## What this plan does not reach

The ladder below ends at **one static pass**: one working position, one zone, one
face, cleaned end to end with the chassis still.

For P0 a **face** is one static pass. A window may have several faces — a canted
bay has three — and each is cleaned from its own position, with the reposition
between faces being the same act as the move between windows. A small window at
several angles is in scope.

What is out of scope is splitting **one face** across several positions. A face
wider than a single position reaches needs zone planning inside one plane, and
that is the P1 case. So the EASY suite may contain small faces at many angles,
and not wide single faces.

P0 is a job-level rate: `30 %` of `EASY` **jobs** completed fully
([the build order](../../docs/development-plan.md#the-build-order)). Between one
static pass and that rate sit three more steps: multi-window job execution
(step 9), navigation inside the job site edge (step 10), and the frozen `EASY`
policy qualification suite (step 13). A failure here is not a shortfall in a
rate; it is a missing link in that chain.

The job step is a different hard problem, not this one repeated: a reposition
between windows is a support cycle, a failure in one window must not end the job,
and the window order decides what "the job was completed" means. Nothing in this
plan measures a job.

## What counts as a succeeded stroke

A stroke is credited only when all five hold. The window in the next section
decides *which* stroke may be attempted; these decide whether it is done.

1. **Carried.** Every accepted waypoint reports an engaged tip, and the
   engaged-set compression is inside `0.005` to `0.015 m`. This is the credit
   rule, not the control rule: the press itself is bounded on the carrier's
   clearance to the estimated pane surface
   ([cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
2. **Continuous.** A swept segment exists only between two consecutive accepted
   waypoints of the same stroke. Never across a stroke boundary, never across a
   gap larger than one waypoint spacing.
3. **On plan.** Credit belongs to the planned stroke's region. Contact on glass
   elsewhere in the pane is not coverage of this stroke.
4. **Seated.** The mast is loaded and settled at every accepted waypoint: the
   deflection along the pane normal is non-zero and the beam holds the contact,
   not a correction step run against an unloaded head. The sideways excursion is
   recorded, and a stroke whose excursion exceeds the credit margin is credited
   lower rather than rounded up.
5. **Complete.** The stroke's last waypoint is reached. A partial stroke is a
   partial result, reported as such.

## The window is a stack of surfaces, not one plane

The window is not a single plane. It is a family of near-parallel surfaces at
different depths along one shared normal:

| Surface | Depth | Modelled as |
| --- | --- | --- |
| Glass | reference | `CleaningStrokeRegion.GLASS` |
| Frame, stile, mullion, reveal, lintel | proud of the glass by the member's exterior depth | the other regions, offset by `proud_of_glass_m` |
| An openable sash | a third depth, neither glass nor frame | **not modelled** |
| A sill | across the bottom of the stroke, not parallel to the glass | a best-effort strip, and a case to introduce |

So acquisition needs two numbers, not a surface: the normal the whole stack
shares, and one reference depth. The per-region offset is already in the plan.
`RegionContactDepths.for_region` returns it and every stroke names its
`contact_region`, so the executor never asks which surface it is aiming at — the
stroke already said.

That is why this is cheaper than a plane fit. A general fit has to decide which
of the four surfaces it is looking at, and the plan has already decided.

The gap is the openable sash. Where a sash stands at its own depth, a stroke
planned as glass runs at the wrong offset, and nothing in the tree models that as
a region. Until it does, a sash window is out of scope rather than silently
mis-planned.

The sill is not a modelling gap; it is an obstruction. It enters from the bottom
of a stroke and it is why the lowest `0.25 m` is best-effort. It needs its own
case so that a stroke which hits it fails loudly instead of being credited.

One naming trap in the current code: `WindowGeometry.frame_id` holds the house
elevation identifier, not a window frame and not a face. When the face layer
lands, that name will mislead; rename it then, not before.

The tool side is the complementary question, and it has its own sensor: a camera
on the mount watches emitters on the head
([hardware mechanism](../../docs/hardware/mechanism.md#brush-pose)), so where the
brush is does not depend on the window model. That camera observes the tool, not
the glass, and the two must not be confused.

## The planning representation is faces and regions

Settled in [policy architecture](../../docs/policy/architecture.md#the-cleaning-map-is-faces-and-regions):
planning reads faces and named regions with a depth per region, and a depth map
is only a producer of that estimate, never the estimate itself.

## The mast's compliance seats the head, and it wobbles sideways

The loaded mast bends. That deflection is not one quantity, and treating it as
one is where the confusion starts. It has a component along each of two axes,
and they mean different things.

| Axis | What the deflection is | What the executor does |
| --- | --- | --- |
| Into the glass, along the pane normal | The preload that seats the head. The loaded beam is a spring and the head sits in it. | Command the carrier gap, hold it, let it settle. This is the load path, and it is not an error. |
| Across the pane, sideways | An oscillation. The tip swings along the glass while the beam is loaded, so the contact point moves in a way that is hard to predict. | Do not chase it with the arm. Bound it, record it per waypoint, and reduce the stroke's credit when it exceeds the credit margin. |

The deflection is not one load and it has no single direction. Gravity acts vertically and
its component perpendicular to the boom pulls the tip across the pane. The
contact reaction acts along the pane normal and pushes the head back from the
glass. The first grows with extension and changes direction with elevation; the
second is the seat itself.

So the tip sits behind the rigid kinematic prediction by a vector that depends on
elevation, extension, and contact load, with one component across the pane and
one along the normal. The two are not interchangeable, and neither is a constant.

Its magnitude for this mast under a working load is **unmeasured**. The
repository's only figure, `0.1127 m`, is a stiffness check of the beam at `6.5 m`
reach under a `5 N` tip load
([simulation ADR 03](../../docs/simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)).
That load case is not a working pass, and the figure predates the `4.5 kg`
sequential mast, so it is not the number to subtract.

The normal component is the useful one. Pressing the carrier to the design
clearance loads the beam by a few newtons, inside the validated `5` to `10 N`
envelope at damping ratio `0.70`. While it is loaded, small base motion, joint
play, and slip change the deflection instead of breaking contact. An unloaded
head has nothing holding it against the pane, so every small disturbance is a
loss of contact.

The sideways component is not an error either, but it is not a seat. It is
movement the plan did not ask for and the model cannot predict, and it is why a
commanded position cannot be credited as a swept point: the tip is not where it
was told to be, and where it went is a wobble. Chasing it with a four metre arm
turns a small oscillation into a large one, so the answer is to bound and record
it rather than to correct it away.

### The motion is not a list of poses

IK is a static map. The machine has mass and inertia, so a list of joint answers
is not a motion: between waypoints the boom accelerates and decelerates, and a
direction change means stopping and going back.

The runtime bounds each joint's velocity, not its acceleration. The backend moves
toward a target by at most a fixed step per tick, so a step in the commanded
target is a step in velocity, and a step in velocity is an impulse into a
compliant structure.

The reversal at the end of a stroke is therefore the largest excitation the pass
applies. A stroke must not end at full press and then back out: the press tapers
over the last part of the stroke and the motion decelerates before the direction
changes. Reversing under full load asks the boom to stop and go back while
loaded, which is the event most likely to start the oscillation the slow pass
exists to avoid.

A stroke is therefore credited on the normal load and is honest about the
sideways excursion. The preload is bounded, not maximised: the carrier clearance
sets the maximum, and the elastic model's validated load and
`maximum_head_deflection_m` set the rest.

This is the part agents miss. The code calls the quantity
`elastic_mast_deflection_m` and every reader treats it as tracking error to
remove; nothing in the tree asks what the deflection is *for*. Along the pane
normal it is a load path. Across the pane it is a disturbance bounded by the
credit margin. It is never simply an error.

## The reward model

Number the strokes `1..N` in plan order. `F` is the lowest index not yet
credited. The window is the first five uncredited indices from `F`:

```
W(F) = the first five uncredited strokes in plan order
```

An attempt at stroke `j` earns `1` when `j` is uncredited and inside `W(F)`, and
`0` otherwise. A zero is not a failure of the stroke; it is an attempt outside
the window, which is no evidence about capability. Crediting a stroke moves `F`
only when the stroke at `F` itself was credited, so an untouched hole pins the
window and caps how far the run can get.

With strokes `1..10` and attempts `1, 8, 10, 5, 4, 3, 7`:

| Attempt | Frontier | Window | Earned |
| --- | --- | --- | --- |
| 1 | 1 | 1,2,3,4,5 | 1 |
| 8 | 2 | 2,3,4,5,6 | 0 |
| 10 | 2 | 2,3,4,5,6 | 0 |
| 5 | 2 | 2,3,4,5,6 | 1 |
| 4 | 2 | 2,3,4,6,7 | 1 |
| 3 | 2 | 2,3,6,7,8 | 1 |
| 7 | 2 | 2,6,7,8,9 | 1 |

The score is `1, 0, 0, 1, 1, 1, 1`. The same window applies inside one stroke,
over its waypoints: any of the next five uncompleted waypoints may be attempted,
so a waypoint can be retried or approached from a neighbour, and a skip of more
than five positions earns nothing.

Why five: it is wide enough that a single stuck stroke does not stop the run, and
narrow enough that the reward still points at the stuck one. A ten-position
window would let a run reach the top of the window and call it progress while the
bottom never worked.

## The coverage metric is a separate instrument

`swept_pane_coverage_ratio` answers "how much glass did the brush sweep". The
reward answers "was this attempt inside the window". Neither substitutes for the
other, and both are needed: a run can be in the window and sweep nothing, or
sweep a lot while never touching the stroke it was asked for.

The current metric cannot separate those, because it takes one flat tuple of
contact points with no stroke identity, no order, and no notion of the plan:

- It joins any two **consecutive list entries** within `0.30 m`, including the
  last accepted point of one stroke and the first of the next, crediting a
  segment the head never swept.
- It also stamps every point as a zero-length segment, so an **isolated**
  contact credits a full brush footprint. Scattered contact therefore
  accumulates coverage without any stroke being executed.
- It measures coverage of the **pane**, not of the plan. A path that touches
  glass in the wrong order, at the wrong place, still scores. Touching every
  part of the pane by accident scores `1.0`.

## The ladder

The rung is the number of strokes planned for the run, cut with the existing
`--max-strokes` flag. Each rung has its own gate, and no rung is raised until
its gate passes.

| Rung | Strokes | What it proves | Gate |
| --- | --- | --- | --- |
| 0 | 1 | The head reaches the planned start, holds the design carrier clearance, and runs one stroke end to end | The stroke is credited; the mast is settled and loaded at every accepted waypoint; no refused pose; it retracts and stops |
| 1 | 2 | The same twice, with the band change between them | Both credited; the second does not degrade the first; no join across the stroke boundary |
| 2 | 4 | Two band changes and both stroke directions | Four of four credited; per-stroke contact is level, not falling |
| 3 | 10 | The top-frame pass plus the first body band | Ten of ten credited; the frame strokes do not spend the body strokes' contact |
| 4 | all | The whole static pass | Pane coverage of the zone at or above the `0.80` minimum, every credited sample on its planned stroke |

A rung gate is per stroke, with the window applied, so a run that credits ten
strokes but never the first one is not a rung 3 pass: the window pins at `F = 1`
and strokes past five earn nothing. Record the reward sequence, not only the
total, so the zeros show where the run was working around a hole.

`clean_window.py` exits `1` whenever coverage is below the minimum, so rungs 0
to 3 exit `1` by definition. Read the stroke measurements, not the exit code.

### Rung results

Every run: seed `801`, `dublin-operable-windows`, window
`house.window.front.centre-east`, stand-off `+0.40 m`, the MuJoCo backend at
commit `85a31d06`.

| Rung | Run | Strokes | Reward | Failed predicates | Accepted | Held compression | Tuft compression (max) | Sim time | Executor wall time | Artifact |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `--max-strokes 1` | stroke 0, `TOP_FRAME_PASS` at `v = 1.485` | `[0]` | carried, on plan | 7 of 7 | `0` to `0.023 m` | `0.0025 m` | `56.2 s` | `17.7 s` | `artifacts/verification/clean/rung-0/` |
| diagnostic, not a rung | `--first-stroke 5 --max-strokes 1` | stroke 5, the first `GLASS` stroke | `[0]` | carried, seated | 3 of 3 | `0.0027` to `0.0057 m` | `0.0006 m` | `10.7 s` | `3.6 s` | `artifacts/verification/clean/diagnostic-first-glass/` |

**Rung 0 fails, and the cause is open.** Stroke 0 runs at `v = 1.485`, `0.055 m`
below the lintel's underside, and waypoint 3 stalled `0.148 m` off plan. An
earlier reading blamed the lintel, from geometry and not from any measured
contact. By the carrier rule of
[cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression),
the stroke is legal: square to the frame, the carrier's upper edge is about
`0.036 m` above the line and clears the lintel, while the bristle tips at about
`0.090 m` overlap it. Which bodies actually touched is not yet recorded. The
upper-reach check, `_boom_clears`, stops short of the head and tests neither the
carrier nor the tufts, which is a code gap against the specification.

**The glass stroke shows that the declared gap is not the achieved compression.**
The executor holds the plan to within `0.008 m` and refuses nothing. The carrier
is held at `0.0705` to `0.0735 m` from the declared pane surface, which is `2.7`
to `5.7 mm` of declared compression. The tufts measured at most `0.65 mm`, and
only the last waypoint engaged one. Two causes are known and neither closes the
gap alone. The curved face carries five discrete rows over `90°`, so the nearest
tuft can stand up to `2.4 mm` short of the continuous sector the carrier bound
assumes. The mast is yawed `-35°`, so the closest point is the bed's end corner.
Next, a static probe in the same scene: press the carrier square to the glass
at a known gap and compare the declared and measured depth. Per step 6, that
fix belongs in the gap, not in the planner.

The pane coverage of this stroke is `0.059` although it was not credited:
requirement 10 credits in-band segments and does not gate them on the
predicates ("a partial stroke is a partial result"), while the reward counts
only a credited attempt. Whether an uncredited stroke may add pane coverage is
an owner question.

## Speed is not the goal yet

A window cleaned in about five minutes is acceptable at this stage. A person
takes one to two minutes. The gap is the price of correctness and it is paid
willingly.

At this stage the pass may not trade settling time for wall time: no shorter
settle, no wider waypoint spacing, no skipped correction step, no reduced tick
budget. Record wall time and simulation time per rung and report them beside the
result, and never gate a rung on them.

The elastic model settles on the order of seconds (`settle_time_s = 5.0`). The
last run covered the whole window in about `22 s` of wall time, which is shorter
than one settle. A pass that fast is measuring transients, so any contact it
reports is a coincidence rather than a sweep.

Speed is its own step, taken after a window sweeps and after the slow run's trace
exists. The ideas are named then — continuous motion instead of stopping at every
waypoint, a feed-forward term from the settled pose, shorter strokes — and each
one is measured against the slow run it replaces. Optimising before the trace
exists is guessing which cost actually dominates.

## What blocks rung 0

Five things, all small, and none is the planner's geometry.

1. **The press is closed on a state the machine cannot produce.** The approach
   stops when a tuft reports `0.002 m` of slide displacement, and
   `BrushParameters.minimum_carrier_clearance_m` is declared, validated, and
   connected to nothing. Replace the bound with the carrier clearance from
   [cleaning ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression),
   and keep the engaged set for credit only.
2. **No per-stroke result.** `WindowCleaningResult` aggregates every stroke into
   one compression pair and one contact count, and `contact_points` is a flat
   tuple. Rung 0 needs, per stroke: the waypoints attempted, which were
   accepted, the contact count, the compression range, the first refused
   waypoint, and the reward sequence. Every gate above is per stroke, so this is
   the second change.
3. **The credit is not attached to the plan.** Coverage must be computed per
   stroke against that stroke's planned region, with joins only inside a stroke
   and no isolated-point stamp. That is the change that makes a random run score
   like a random run. It belongs in `planning.py` beside the existing metric,
   with the July observations kept: consecutive samples are still joined, because
   point stamping under-counts a correct sweep.
4. **A refused pose kills the run.** `_execute_pose` gates on
   `MastStrokeEnvelope.permits`, which checks the elevation band and the stroke
   and does not check yaw or the extension lower bound. `_servo_to` adds
   `_joint_increment` steps without clamping back to the joint band, so the
   servo can walk a joint outside it; the only check left is the runtime, which
   refuses the actuator command and raises. A pose the machine cannot hold is a
   property of the plan, not an exception: record the waypoint as unreachable
   and keep the rest of the stroke. The same solver is also why consecutive
   waypoints disagree: `solve(..., initial=None)` runs five seeds and keeps the
   best, so two neighbouring targets can land on different solution branches.
   Each waypoint must seed from the previous one and refine locally, never
   re-seed globally.
5. **The contact channel does not exist.**
   [ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
   names the effort residual against a free-space baseline as the contact
   channel. The observation contract carries no joint effort, so the residual
   cannot be computed, and no baseline exists to compute it against. Until both
   land, the carrier bound applies to a commanded gap rather than an achieved
   one, and a result has to say so.

## Rules

- **Never trade settling time for wall time.** A rung is not made faster to fit a
  session, and a pass that finishes in seconds has measured transients.
- **A contact failure is not a planning failure.** Do not touch the planner's
  stroke geometry while a rung's strokes fail to sweep. A geometry change at a
  contact failure re-plans around the bug and hides it.
- **Do not raise the rung to make a rung pass.** A two-stroke run that credits one
  stroke is a one-stroke result, and it is recorded as one.
- **A reward zero is evidence, not a verdict.** It says the attempt was outside
  the window. It says nothing about the stroke until the stroke itself is
  attempted inside it.
- **Keep every run.** The rung, the seed, the stand-off, the plan, the result,
  the reward sequence, and the recording go in `artifacts/`, and the numbers go
  into a row here before the next rung starts.
- **The reach envelope stays.** It is the gate July proved was missing, and it
  is correct to refuse a window the machine cannot hold. A refusal at rung 4
  with the numbers that say why is a result; a crash is not.

## Order and handoff

The specification changes are committed: [ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression),
[ADR 07](../../docs/policy/features/cleaning/ADR.md#07-the-job-counts-windows-and-a-face-is-the-unit-of-a-working-position),
the requirements, the data models, and the cases in
[testing](../../docs/policy/features/cleaning/testing.md). Implementation waits
for the owner's review, as the repository rule requires.

Every decision documented on this branch lands before the static pass sweeps;
otherwise a later change to the machine invalidates the pass. Steps 1 to 6 are
the press; the machine work in
[the checklist's order of work](spec-to-code-checklist.md#order-of-work) — the
plan view, the per-edge stability gate, measured tilt, the outrigger mount
height and lock, the elevation lower stop, the compression and brush design,
and faces — lands alongside the press work, because none of it needs a credited
stroke.

1. The effort channel and the free-space baseline. Done.
2. The carrier-clearance bound, replacing the tuft-displacement press. Done.
3. Per-stroke identity and the reward sequence in the result. Done.
4. Per-stroke coverage credit against the planned stroke. Done.
5. The survivable refusal, with each waypoint seeded from the last. Done.
6. Run rung 0 and record it. Run; it fails, and the failure is in the press or
   in the measured gap, and it is fixed there.
7. Rungs 1 to 3 in order, one run each, once the machine work has landed. A
   rung run before then is development evidence and is rerun.
8. Rung 4, the recording, and the `manual-verification.md` row.

The rung that first fails bounds the cleaning work only. Cleaning work past it
(the runoff strip, the second-pass box, the fake safety gate yaw in
[the cleaning todo](../../docs/policy/features/cleaning/todo.md)) waits for a
static pass that sweeps; the machine work does not.

## Open questions

- **Does the window map carry an uncertainty per region?** The carrier bound is
  only as good as the plane and the offsets, and `WindowAssembly` has no error
  bound to compute the budget from. It is the difference between a bound that is
  argued and one that is computed.
- **Does a stroke run as a continuous drag, or stop at every waypoint?**
  Continuous motion is listed under speed, and it may be a stability decision
  rather than a speed one: every stop re-excites the beam. It changes the press,
  `ticks_per_waypoint`, and the per-stroke measurement.
- **What tolerance invalidates a claim?** The
  [evaluation rule](../../docs/evaluation/architecture.md#the-measurement-is-not-the-policys-claim)
  invalidates an attempt whose claim and measurement disagree beyond a recorded
  tolerance, and the number is not set.
