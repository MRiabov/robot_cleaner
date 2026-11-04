# Development context

What is true now: what is built and proven, what is assumed or unverified, and
which gaps block the next step. This is the only document allowed to go stale,
and it is rewritten every batch. The build order is
[the development plan](development-plan.md), and open work is in the owning
`todo.md`, indexed by [the todo ledger](todo/README.md).

## Where the work stands

The runtime, the safety layer, the reference planner, and the scene generator
exist. The robot's simulated motion is the open blocker: the drive is a
rear-wheel differential on passive front casters with no yaw-rate loop, so a
held key reaches its target rate and a quick reverse-turn keeps the old yaw
before the caster unwinds
([backend](simulation/backend-mujoco.md#wheel-traction)). The model-backed
policy is not started.

| Part | Status |
| --- | --- |
| Runtime and actuator command path | Built: workflow state and physical mode are separate, an actuator command is checked for operator, workflow state, physical mode, freshness, and sequence, and a refusal carries a reason code |
| Safety and stability | Built: drive and mast exclusion, outrigger and support-load preconditions, freshness bounds, parameterised stability with support polygon and overturning moment |
| Reference policy | Built as a fixed-rule planner: window order, cleaning path, and navigation against the job specification, in `policy/`. No motion-backed acceptance has passed for any of them |
| Scene generation | Built: the residential scene specification, one terrain height map, OpenUSD export with a sidecar, imported-asset preparation, and a review harness |
| Evaluation | Built as contracts: job record, episode trace, the three readers, policy qualification and challenge sets, counted job attempts |
| The articulated robot | **Built, not accepted.** The simulator builds the versioned URDF with four collidable wheels; the rear pair is driven through axle velocity actuators and the front pair is on passive swivels with a rounded tread contact. The mast, outriggers, brush, and cameras are built. The wheel-motion test passes; the articulation, brush, and passive-bending cases are not accepted |
| MuJoCo backend | **Built, not accepted.** The package builds the URDF and a generated scene, resets settled, steps, observes, drives from the keyboard, and executes a whole-window plan. The mechanism, cleaning, and navigation cases are not accepted |
| Brush pose channel | **Built, not accepted.** The camera measures position and shape; the head orientation is the head inertial unit's input, so the constellation is a translation solve rather than a planar pose. The head group is four coplanar markers on the bottom face, the section markers are pinned at the section exits, and the estimator bounds the solve at a `1.0 px` centroid, with `0.1 px` as the stretch ([ADR 29](hardware/ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)). The simulator projects exact centroids and supplies the camera and head orientations from the mechanism's own frames, standing in for the inertial units. The camera does not turn in the simulator, so the measured-direction path is not exercised, and the estimator spends the direct head-group bound rather than the section-shape fusion. The marker bench is P2 |
| Scene content | **Not accepted.** No batch of 3D scene objects has passed its review, and earlier schematic reviews are not scene measurements |
| Policy-ready data handoff | **In progress, nothing accepted.** Scene validation, policy observation binding, reader separation, and raw episode recording exist as contracts behind the runtime contract |
| Prediction-origin contracts | **Not started.** No prediction-origin contract has been accepted |
| Model-backed policy | **Not started.** No weight, dataset, or capability has been measured |

The documentation cutover has landed: the tree, its links, its size limits, and
its feature document sets are gated in pre-commit and in CI. The code
restructure that moved the modules into the epic and feature tree has landed
through PR 13 and the demo-surface decision: the shared geometry primitives,
`simulation/scene`, the runtime and policy epics, the simulation backend,
renderer, and hardware definition exist, and the composition root is gone. The
one-time move map and its checker were retired once every row was a `keep` at
its current path. Both run before step 1 of [the build
order](development-plan.md#the-build-order).

The consequence is one rule: until the articulated robot moves through contact
on the P0 simulator backend, no policy result counts as robot execution.
Contract, scene, generator, and fake-environment work may continue; none of it
may be reported as a robot doing a job.

The first contact table did not collide. `p0-scene-physics-v1` copied MuJoCo's
default contact softness into every material and flipped the sign of
`solref`, so `(-0.02, -1.0)` meant `0.02 N/m` and `1 N·s/m`; every
`STATIC_COLLIDABLE` box behaved as if absent, and the head passed into window
members and the robot through the building on a run that looked merely badly
framed. Removing solver softness from the material table, and the brush's own
contact pair, are specified in
[the MuJoCo backend](simulation/backend-mujoco.md#scene-contact-is-not-configured)
and
[hardware-definition ADR 10](simulation/hardware-definition/ADR.md#10-the-brush-owns-its-contact-stiffness),
and are not implemented. Until they are, no contact result from this backend is
a mechanism result.

A support-feasible stand-off is not yet a reach-feasible one. At seed `801` on
`house.window.front.centre-east`, the front planter stops the left outrigger at
`0.164 m`, below its `0.24 m` interlock, at a `+0.40 m` stand-off. At `+0.20 m`
both outriggers deploy, but the loaded mast reaches the `1.047 rad` elevation
stop with the top-frame waypoint still `0.14 m` short. At `+0.30 m` the top pass
instead stops against the lintel: `cleaning_head`, `tuft_2_5`, and `tuft_3_5`
are in contact with `house.window.front.centre-east.lintel`, and the stroke
refuses. The reported `reachable_upper_y_m` of `1.53 m` is measured on the
unloaded kinematics and checks the boom line, not the bed's tip envelope, so it
is optimistic on both counts.

The frame regions inherit that limit. At the same position the reachable floor
is `0.262 m`, and the plastic bottom rail's lane sits at `-0.055 m`, below it:
the plan emits no bottom-rail stroke, records the region best-effort, and
`frame_pass_complete` is false. The stiles and mullions are swept from the
floor up, and the east stile's lowest waypoint still misses joint travel by
`0.067 m`. The plan is right; the working position or the elevation lower stop
is what has to change before the frame acceptance can pass.

The bed meets the pane at an angle, and the angle sets the press. The mast has
no wrist, so the quarter cylinder carries the working elevation band
([hardware mechanism](hardware/mechanism.md#cleaning-head)): on the seed `801`
stile the measured presentation runs `35` to `58` degrees from the pane normal,
against the `5` degrees the brush table calls `maximum_tilt_rad`. The tips stand
radially off the carrier, so the carrier gap that holds a compression scales
with the cosine of that presentation
([cleaning ADR 06](policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)):
the design `0.010 m` press needs a gap of `0.047` to `0.055 m` along that
stroke, and the tracked loop reaches `0.040` at the top waypoints but leaves
`0.052` to `0.063 m` at the rest. Two waypoints seat at `19` to `20 mm` of
compression; the others hold `0` to `3 mm` and stay uncredited on `CARRIED`.
Where the press does land, the bed is wedged and the in-plane error stops
converging (`35` to `51 mm`), so those waypoints fail `ON_PLAN`. The press law
is right; the reachable gaps and the lateral compliance are what have to change
next.

A window cleaner cleans downward or side to side; up is only a return
([cleaning ADR 11](policy/features/cleaning/ADR.md#11-a-cleaning-pass-goes-down-or-across-up-is-a-return)).
The pane coverage bands currently sweep upward because a loaded downward pass
asks the extension axis to retract, which it cannot do. That is a mechanism
workaround, not the intended direction, and it is recorded here as the gap to
close.

The credit and the measurement are not yet the area the brush covers. A pass is
judged by `ON_PLAN` on a single carrier point against a `0.020 m` margin, and
the point is the mean of every tuft tip, which the convex bed puts about
`0.081 m` behind the tangent point. The measured quantity is therefore a point
on a patch, and at a `45` degree presentation it reads roughly `100 mm` from the
commanded boom-axis point even when the joints sit at the commanded pose. The
area credit (`swept_fraction`) exists and is truthful; the waypoint gate in
front of it is not
([cleaning ADR 12](policy/features/cleaning/ADR.md#12-a-pass-covers-an-area-a-waypoint-is-one-sample-of-it)).

The press is not yet preloaded. The run reaches the pane and then holds a gap;
nothing sets a floor above the head's wobble, and the wobble and restitution of
the mast and the bristles have not been measured
([cleaning ADR 13](policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)).

The measured mast kinematics used to hold the elevation pivot at one point of
the world frame while the turret turned. The trunnion stands `0.139 m` from the
yaw axis, so the pivot swings on that circle and a fixed point is wrong by
`21.7 mm` at the `0.18 rad` a stile lane uses and `59.4 mm` at `0.5 rad` ([the
mast-kinematics
derivation](../scripts/numeric-derivation/hardware/mechanism/derive.py)).
The kinematics turn the pivot now
([simulation hardware-definition ADR 12](simulation/hardware-definition/ADR.md#12-the-kinematics-turn-the-pivot-with-the-turret)),
and what remains between the kinematics and the measured tip is the boom's own
bend and weight: `4.9 mm` at a stile's yaw and `10.6 mm` at `0.5 rad`.

The frame strokes also ran into the wall returns. The reveals stand `60 mm` in
front of the frame face and the lintel `250 mm`, so a `0.38 m` bed centred on a
`110 mm` stile reaches across the reveal, and the top pass ran under the
lintel. Moving the stiles inboard to `u = 0.160` and `1.152` and lowering the
top pass to `v = 1.440` keeps the head's box clear in the pane plane and leaves
the bed's end tufts `96 mm` into the stile
([cleaning ADR 10](policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)).
That placement is necessary but not sufficient: running the two placed stiles,
the head still touched the lintel for `1871` ticks and `reveal.west` for `144`
ticks, because the in-plane tracking error at a stile waypoint is larger than
the clearance between the member and the return. The contact is also why the
press never seats: the actual tuft compression peaked at `0.6 mm` while the
carrier-gap channel reported up to `24.6 mm`, since the head rested on the
lintel instead of the pane. A 30 mm plan clearance did not remove the contact
(`1480` lintel ticks, `93` reveal ticks). A measured wall contact is a
failure, and the member beside a return is credited from the side of the bed
that passes over it, not from a gap at its centre line.

## What is proven

These claims are backed by a test or a measurement in this repository.

- An actuator command reaches a simulator adapter only after the runtime accepts
  it, and the same actuator command is refused in the wrong physical mode, in a
  fault lockout, at an emergency stop, and when it is stale.
- An emergency stop preempts every workflow state and disables drive, mast, and
  water.
- The stability check refuses insufficient outrigger load, stale wind and load
  input, an unsafe slope, and a negative margin, and an adverse force cannot
  improve the margin at a fixed pose.
- The scene generator produces one height map and one ground entity per scene,
  a house-to-road grade inside `1.5 m` carried by that height map and read by
  the house, the hardscape, and the garden components, and an OpenUSD stage
  whose sidecar maps every semantic id to a prim.
- A scene is validated before a backend may load it: a mismatched manifest,
  OpenUSD stage, or sidecar is refused rather than repaired.
- The policy qualification accounting keeps one outcome per counted job attempt,
  and a failed or missing attempt cannot be dropped.
- The optical brush-pose channel recovers the simulator's head position and its
  pivot-referenced deflection on the `3.0 m`, `0.8 rad` case. The simulated
  projection is exact, so the measured residual is at the micrometre scale
  there, while the estimator reports the conservative `2.9 mm` gap bound the
  `1.0 px` centroid precision implies. The cleaning run closes on it and records
  `brush_pose_channel`; the test's bounds are `2 mm` and `20 mm`.

## What is measured, and what it was measured on

- MuJoCo compiles a representative scene in `4.4` to `7.4 ms` and steps at `4.5`
  to `15` times real time with the brush in contact, in about `129 MB`, against
  Genesis at `98.7` to `220.6 s` to build and below real time. The measurement
  is
  [the CPU benchmark](simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md).
- The mast's static deflection under the reference head, contact, hose, and
  lateral loads matches a closed-form carbon-tube reference at `0.1127 m`. That
  is a check on the mechanism description, not on a physical mast.
- Runtime throughput on the hot path: the mechanism and safety loop runs at
  `100 Hz`; the elastic-mast diagnostic in the development profile is sampled at
  `10 Hz` and at every step in the production profile.
- Choosing a working position is paid on every press, and nothing specifies how
  it should be done. Measured 2026-11-03 on seed 801
  (`house.window.front.centre-east`, this laptop's CPU), one
  `plan_working_position` call takes about `0.35 s` after `efb6343d` made the
  search one batch of array operations; before that change the same search took
  `49.2 s` over 12,245 mast pose solves, with 3.43 million scalar
  `MastKinematics.brush_point` calls of about `15 µs` each. It tries 49
  stand-offs (`-4.0` to `+0.8 m` in `0.1 m` steps). At each one it samples the
  pane every `2 cm` up from the sill, solving the mast pose by an iterative
  Newton method from several starting poses (up to 40 iterations, a numerical
  Jacobian of 4 evaluations each). Probe builds take about `1.5 s` each and the
  stroke plan about `0.3 s`. The review's `P`, `Y`, and `G` pay this every
  press, and `plan_supported` pays it once more for a stand-off that then fails
  outrigger preparation.
  [Navigation ADR 03](policy/features/navigation/ADR.md#03-the-working-position-is-derived-not-a-constant)
  decides that the position is searched, but no document decides the search
  grid or the mast pose solver; both arrived with the code. The review runs the
  search in a child process so the window stays responsive.

Every other number in this repository is a design target, a manufacturer quote,
or a simulator result on the legacy backend, recorded before that backend was
removed. None of it is a physical measurement of this machine.

## No acceptance has happened

As of 2026-11-01 the owner has not watched a recorded run and recorded a verdict
for any case in any feature's `verification.md`. **No acceptance has ever
happened for real.** Earlier statements that a case was "accepted" were agents
reporting their own runs as if they were owner verdicts; they are false
positives and carry no weight. A green test, a recording, a plan, and a report
are not acceptance. The only acceptance verdict is an owner verdict kept with
the output, and no such verdict exists.

## What is assumed, not verified

| Assumption | Value used | Why it is unverified |
| --- | --- | --- |
| Side access clear width | `0.8 m` | A hypothesis until representative Irish and UK gates and paths are measured |
| Mast mass | `4.5 kg` design, `1.5 kg` unpowered reference | The specification is `4.5 kg` or less; the section breakdown and the mass at each extension step are unknown |
| Cleaning head mass | `350` to `500 g` brush plus mount, hose, and retained water; the camera package is mast mass | Not assembled or weighed |
| Chassis mass, target | under `10 kg` dry, about `20 kg` wet, mast excluded | A P2/P3 mass-reduction target, not the P0/P1 machine |
| Chassis mass, P0/P1 | `22.773 kg` dry plus a `9.98 kg` tank, one component list | The study's `21.8 kg` plus the parts it does not describe; the masses are study arithmetic, not a scale measurement |
| Water use | `1.0` to `1.5 L/min` | Planning figure |
| Onboard tank | `10 L` candidate | Chosen to fit the mass target, not measured |
| Battery runtime | 4 hours | A target |
| Wind limits | Dublin non-winter, lateral gusts | No measurement at a real job site; the limit is a simulation input |
| House-to-road grade | near level to `30` degrees within `1.5 m` of elevation | A scene range derived from the typology research, not a survey |
| Price and subscription | about `$4,000` and about `$2,500` per month | A business hypothesis |
| Physical dynamics | simulator parameters | Not calibrated against hardware; transfer is P2 |
| Brush pose detection chain | every marker found, no false marker, and a `1.0 px` centroid precision the estimate is bounded at | The ideal chain the simulator and the estimator share; the marker bench and the real detection chain are P2 |

## Gaps and risks

1. **The robot can drive but cannot yet prove the cleaning mechanism.** The
   wheel-motion test covers travel and stopping through contact; the mast,
   outrigger, brush, and passive-bending cases are not accepted, so the cleaning
   and navigation acceptance cannot be closed, and no later policy measurement
   means anything.
2. **The backend migration is unfinished.** MuJoCo is the only simulator and
   Genesis is removed, but the mechanism re-proof, the first motion-backed
   cleaning and navigation acceptance, and the scene loading stage still wait on
   measured acceptance.
3. **Scene content is behind.** The scene generator produces structure; the
   scene-object families that make a scene legible, and the review that accepts
   them, are not delivered.
4. **The policy is oracle-backed.** Every belief-state field the policy reads is
   currently supplied by the job specification or by a fixed rule. Nothing has
   been measured against a model-backed prediction.
5. **Data adequacy is unproven at the consumer.** The common data audit passes
   on the sources it was run against; no consumer-specific audit has been run
   because no consumer dataset exists yet.
6. **The policy qualification bar is far away.** The P2 bar needs an accepted
   scene set, an accepted robot, accepted policy-ready data, and a model-backed
   policy that has never been measured; the P0 and P1 bars are lower and are
   reported first.
7. **Physical parameters are guesses.** Stability, wind, and cleaning force rest
   on estimates with wide uncertainty; the stability check keeps that
   uncertainty explicit rather than pretending it away.

## How this document stays true

A batch that changes what is built updates this document in the same change. A
claim moves from *assumed* to *proven* only with the test or measurement that
proves it, and a claim that is no longer true is deleted rather than softened.
