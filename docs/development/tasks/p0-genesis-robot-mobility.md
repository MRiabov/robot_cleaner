# Agent Task: Model And Move The Genesis Robot

Status: R3 coupled-telescope correction in progress; manual acceptance pending
Owner: Maksym Riabov
Branch family: `feature/m3-r1-*`
Base: `origin/main`, then the previously merged `M3-R1` batch
Remediation ID: `M3-R1`

## Outcome

Genesis contains a recognisable, articulated three-dimensional model of the
window-cleaning robot, not a box with decorative wheels and semantic joint
names. Its four wheels physically propel the instantiated chassis forward and
backward and steer it through left and right curves. Its stabilizers, mast yaw,
mast elevation, telescopic extension, and cleaning head visibly move through
simulation time. The cleaning head includes a visible brush whose deliberately
coarse compliant contact volume compresses against glass and recovers after
release without simulating individual bristles. Runtime commands use those
working mechanisms and controllers;
they do not make a task appear to move by writing the free base, assigning a
final joint position, or changing fake localization.

This reopens
[Milestone 3](../../software/implementation-plan.md#milestone-3-robot-simulation-foundation).
The task deliberately puts the unusual work first: model the robot, make the
complete model move in a minimal Genesis scene, and only then connect it to the
existing runtime and downstream scenarios. Schema design, trace packaging,
CLI polish, and broad test matrices are supporting work and cannot precede or
substitute for those physical demonstrations.

## Current Failure, Preserved As Baseline

The checked-in `p0_robot.urdf` and adapter are useful prototypes, but they do
not constitute the required robot:

- the chassis is one blue box and the four wheel cylinders are fixed,
  visual-only links with no collision geometry, inertia, wheel joints, or
  drive controller;
- the stabilizers are invisible collision spheres on abstract prismatic axes,
  not visible articulated legs and feet;
- the elevation actuator body and rod are fixed decoration and do not remain
  visually coherent as the mast changes elevation;
- the mast is a pair of rectangular bars rather than visibly nested
  telescopic stages with a modelled mount and cleaning-head assembly;
- the cleaning head is a smooth blue box with no visible bristle/tuft structure
  and no compliant brush-contact material;
- the only render assertion counts blue pixels, so missing parts, intersections,
  floating geometry, bad scale, and an implausible pose can all pass;
- `execute_drive()` writes velocity to the six free-base DOFs and advances one
  step instead of actuating wheels over a duration;
- `execute_mast()` assigns final joint coordinates and advances one step instead
  of controlling an actuator trajectory; and
- the delivered M7 scenario advances `FakeEnvironment` localization rather
  than the Genesis body.

A previous diagnostic command of `0.1 m/s`, `0.2 rad/s` for `1 s` produced only
about `0.016 m` translation and `0.014 rad` yaw while the chassis dropped about
`0.033 m` and pitched about `0.24 rad`. Preserve this as evidence of the failed
path; do not tune a replacement to make that old command-result object pass.

## Source Requirements

- Product requirements: [ROB-001 through ROB-006](../../product/prd.md#1112-p0-robot-simulation-qualification), [MOB-008, MOB-014, MOB-015, and MOB-017](../../product/prd.md#111-mobility), and [ARM-010, ARM-012, and ARM-013](../../product/prd.md#112-arm-and-reach).
- Implementation milestone: [Milestone 3](../../software/implementation-plan.md#milestone-3-robot-simulation-foundation).
- Owning architecture: [P0 Genesis robot model and motion](../../software/simulation/architecture.md#11-p0-genesis-robot-model-and-motion) and [runtime integration](../../software/simulation/architecture.md#7-runtime-integration).
- Hardware inputs: [chassis](../../hardware/architecture.md#4-chassis), [mast axes](../../hardware/architecture.md#51-axes-of-motion), [chassis concept drawing](../../images/chassis_concept_draft.png), and [mast concept drawing](../../images/mast_angle_guidance_cad_draft.png).
- Decisions: [URDF/Xacro robot description](../../decisions/0001-genesis-robot-description-format.md), [P0 articulated model and drive abstraction](../../decisions/0006-genesis-p0-robot-model-and-drive.md), and [coupled telescope and measured tool pose](../../decisions/0012-coupled-telescope-and-measured-tool-pose.md).

## Dependencies

- M1 supplies typed bounded drive and mast commands, results, faults, and
  simulation-time semantics.
- M2 supplies drive/mast mutual exclusion, stop/E-stop, watchdog, freshness,
  and physical-mode authorization.
- The pinned Genesis version, URDF loader boundary, CPU/EGL path, current robot
  reference images, and stable semantic identifiers are reusable.
- The model may use Genesis-supported URDF primitives and checked-in low-poly
  visual meshes. It must not introduce a second hand-maintained MJCF model or
  depend on production CAD.

## Selected P0 Mechanical Abstraction

The implementation is not blocked on another drivetrain study. For P0:

- the robot is a free articulated rigid body loaded from canonical URDF;
- all four wheels have collision geometry, inertial properties, and continuous
  revolute joints about the physical axle direction;
- the left wheel pair shares one target angular velocity and the right pair
  shares another, producing a four-wheel differential/skid-steer abstraction;
- curved left and right motion is required; zero-radius turning and calibrated
  tyre slip are not claimed;
- the base moves only from wheel actuation and contact after reset;
- mast yaw, elevation, extension, stabilizer deployment, and the elevated
  camera use bounded Genesis joint controllers;
- the mast-yaw servo is enclosed below the black circular turntable;
  `mast_yaw` represents its chassis-to-turntable output axis and rotates the
  complete upper mast assembly without adding hidden hardware as exterior
  geometry;
- the elevation joint remains the independent P0 coordinate. The visible
  linear actuator must follow the pose coherently, but P0 does not claim a
  calibrated closed-loop linkage or actuator load model;
- telescope extension is one independently controlled semantic coordinate.
  The first prismatic stage is the controller leader and the other three are
  equal-travel constraint followers. All four remain visible, measured, and
  limit-checked; this P0 coupling does not select the eventual pneumatic or
  internal-cable physical transmission;
- the head backing remains a rigid URDF link while one coarse
  `gs.materials.PBD.Elastic` volume represents the compliant brush medium. Its
  backing-layer particles are attached to the rigid `cleaning_head` link; the
  remaining particles deform and recover through rigid-PBD coupling. A
  low-polygon tufted surface supplies the visible bristle character.

This is a bounded software-simulation model. It is not a production drivetrain,
CAD, suspension, tyre, actuator, or sim-to-real decision.

## Contracts And Invariants

- Robot and site coordinates use metres, seconds, radians, and SI-derived
  units. Robot `+X` is forward, `+Y` is left, and `+Z` is up. Positive chassis
  yaw is counter-clockwise about `+Z` when viewed from above.
- The controller exposes semantic forward wheel speed independent of the raw
  URDF axis sign. With effective wheel radius `r`, left/right ground-contact
  centre spacing `t`, desired forward speed `v`, and positive yaw rate `w`, the
  normalized targets are `left = (v - w*t/2)/r` and
  `right = (v + w*t/2)/r`. The Genesis binding owns any per-joint sign change.
- One versioned set of wheel, articulation, contact, and controller parameters
  drives the direct R2-R4 demonstrations and R5. Runtime integration must not
  tune a second version of any mechanism.
- One versioned brush configuration owns its footprint, rest thickness,
  particle size/count, attachment selection, PBD compliance/relaxation,
  friction, solver iterations, contact mode, and performance measurements.
  `soft_contact` is required for cleaning/contact evidence. `visual_only` may
  omit the PBD entity for drive/navigation-only workloads but is a different
  recorded capability mode and cannot silently satisfy cleaning acceptance.
- An initial pose setter may place the robot before the scene is stepped. After
  reset/placement, qualifying R2-R4 trajectories may call Genesis joint
  controller APIs but not free-base or joint-state setters.
- Drive controller targets remain active over simulation steps until replaced
  or halted. Mast/stabilizer targets complete from measured state/tolerance or
  fail by a bounded simulation-time timeout; a command method returning does
  not itself mean the mechanism completed.
- Stable semantic actuator, link, contact, and camera IDs remain the public
  boundary. Raw Genesis indexes, tensors, and API types do not escape the
  Genesis adapter in R5/R6.
- Genesis owns reset, stepping, contact integration, and simulation time.
  Wall-clock sleeps or animation timing never advance qualification state.
- Driving and mast/stabilizer motion remain mutually exclusive. No visual or
  controller change weakens M2 authorization, stop, watchdog, fault, or E-stop
  behavior.

## Scope

### In Scope

- A complete P0 visual and collision assembly for the chassis shell, four
  tyres/wheels and hubs, yaw turntable, trunnion, elevation actuator depiction,
  nested mast stages, rigid cleaning-head backing, visible bristle/tuft surface,
  coarse compliant brush volume, front stabilizer legs and feet,
  front/rear/elevated/head camera housings, and the fixed mounts that connect
  them.
- Functional wheel, yaw, elevation, extension, stabilizer, and elevated-camera
  joints with explicit axes, limits, inertias, collision roles, and stable
  semantic names.
- Direct Genesis demonstrations of wheel-propelled drive and time-progressive
  articulation on the complete model before runtime integration.
- Bounded wheel-velocity and mast/stabilizer position controllers, then their
  binding to existing simulator-neutral runtime commands.
- Measured body, joint, wheel-contact, support-contact, collision, and stop
  outcomes sufficient for M5/M7/M8 and later policy work.
- Actual Genesis camera renders and motion sequences reviewed visually at the
  resolution produced, plus focused numeric acceptance checks.

### Out Of Scope

- Production CAD parity, detailed body panels, fasteners, internal electronics,
  exact hose routing, fluid simulation, individual-bristle physics, calibrated
  brush force/cleaning quality, suspension, tyre deformation, calibrated
  friction/slip, backlash, or system identification.
- Physical motors, firmware, encoders, Raspberry Pi packaging, board
  transports, manufacturing, HIL, or formal sim-to-real validation.
- Reopening M1/M2 safety semantics, autonomous route planning, perception,
  model training, or learned action selection.
- Building a general robot-description framework, general telemetry platform,
  or custom dynamics engine.

## Execution Rules

1. Execute the first unaccepted batch below whose dependencies are merged.
2. Start each model/motion batch from the named visible Genesis outcome. Add
   only the loader, control, observation, or test code required to obtain and
   trust that outcome.
3. `R1` through `R4` use a minimal direct Genesis demonstration. Do not route
   them through the runtime kernel, policy, M5, M7, or a new artifact framework.
4. Do not close `R5E` runtime integration until direct wheel motion,
   articulation, elastic mast mechanics, and compliant brush contact have
   passed independently on the complete robot. Historical rigid R5 work is
   retained but cannot satisfy this corrected dependency by itself.
5. A batch cannot pass from URDF/XML inspection, mocked entities, semantic-name
   lookup, command acceptance, a final pose, or a still render alone. Movement
   requires an actual time sequence rendered and measured from Genesis.
6. Tests and manifests document a working mechanism; they are never the
   mechanism. If the model falls, wheels fail to propel, joints explode, or
   geometry disconnects, work on that physical failure instead of expanding
   schemas, CLIs, traces, CI, or downstream adapters.
7. Every changed robot model or controller receives a fresh visual review. The
   implementing agent records concrete observations, and a fresh agent context
   or human accepts the batch after its implementation and evidence merge.
8. Use one coherent implementation PR per batch unless a measured repository
   constraint requires two. Do not split “plumbing,” “verification,” and the
   actual movement into separate foundation projects.
9. Every PR runs `just check` and the focused command named by its batch. `just
   ci` is the final integrated gate, not a reason to defer the direct motion
   result.

## Delivery Batches

| Order | Observable result | Depends on | Status |
| --- | --- | --- | --- |
| `R1` | The complete articulated robot is present and visually reviewed in Genesis | current prototype | Accepted by product owner 2026-07-17 |
| `R2` | Its wheels propel it forward, backward, left, right, and to rest | `R1` | Accepted by product owner 2026-07-17 |
| `R3` | Its stabilizers and mast visibly articulate over time while the chassis remains stable | `R1`, reuse `R2` contact setup | Reopened: replace four independent stage controllers with one coupled telescope coordinate |
| `R3E` | The extended carbon mast bends and recovers under versioned loads using the separately selected mechanics representation | `R1`, `R3` | Accepted through the direct mechanics result and R5E integration 2026-07-16 |
| `R4` | The coarse compliant brush compresses against a pane and recovers within its compute budget | `R1`, `R3`, `R3E` | Accepted direct and on the elastic runtime head 2026-07-16 |
| `R5` | Existing runtime commands drive the accepted wheel, mast, and brush-capability modes | `R2`-`R4` | Elastic runtime binding accepted through R5E 2026-07-16 |
| `R5E` | One runtime robot combines R3 articulation, passive R3E mechanics, and R4 brush contact with neutral observations and faults | `R3E`, `R4`, `R5` | Reacceptance pending coupled telescope and measured tool pose |
| `R6` | M5 and M7 succeed using measured Genesis robot movement and cleaning contact | `R5E` | Reacceptance pending guarded Cartesian M5 rerun; prior M8 pane-geometry failure retained |

Evidence is produced with the batch that owns the mechanism. There is no
separate “verification plumbing” batch.

`R3E` is owned by the
[elastic-mast mechanics task](p0-genesis-elastic-mast.md). R1's rigid 3D mast
stages remain appropriate for visual/articulation review but cannot establish
full-reach deflection, stability, alignment, or cleaning-contact acceptance.

The original R3 evidence below is preserved as diagnostic history, but its four
independent extension controllers are superseded by
[Decision 0012](../../decisions/0012-coupled-telescope-and-measured-tool-pose.md).
R3, R5E, and R6 must be rerun with the corrected topology. The implementation
and Cartesian safety handoff are tracked in the
[coupled-telescope task](p0-coupled-telescope-cartesian-safety.md).

## R1 — Complete Articulated Robot Model

### Deliver

- Replace the fixed visual wheels with four named wheel/tyre assemblies whose
  URDF links each contain visual, collision, and inertial geometry and whose
  joints rotate about correctly aligned axle axes.
- Model every visible assembly named in Scope. Primitive or low-poly geometry
  is acceptable when it preserves the known silhouette, attachment, swept
  envelope, and scale; a placeholder box is not acceptable for an omitted
  mechanism.
- Model a rigid cleaning-head backing/carrier plus a visibly brush-like working
  face. Use a low-polygon tufted, ridged, or coarse-row surface whose silhouette
  and edge views visibly contain bristles/tufts; do not use a smooth cuboid or
  thousands of separately simulated/rendered filaments.
- Keep visual detail separate from conservative collision primitives. Every
  part that can support, propel, collide with, or constrain the robot has an
  active collision representation; cameras and purely decorative housings may
  be visual-only and must be labelled as such.
- Make the initial mobility pose coherent: mast contracted to the documented
  P0 length represented by the current model, held near the documented
  approximately `75 deg` travel angle, cleaning head secured, stabilizers
  retracted, and no parts floating or visibly intersecting.
- Provide inspectable joint limits and minimum/mid/maximum posed renders for
  stabilizers, yaw, elevation, extension, and elevated camera.

### Acceptance

- [x] Genesis loads one free articulated robot and resolves the four wheel
  joints plus all required mast, stabilizer, camera, link, and contact IDs.
- [x] Front, rear, left, right, top, bottom, and two opposing three-quarter
  Genesis views show the actual runtime model at a known scale.
- [x] Separate neutral, edge/wireframe, semantic-member, and active-collision
  overlay passes derive from the same runtime geometry.
- [x] The review inventory explicitly accounts for chassis, four wheels/hubs,
  yaw base, trunnion, actuator body/rod, every represented mast stage, cleaning
  head backing, visible bristle/tuft surface, both stabilizers/feet, and all four
  camera roles.
- [x] The implementing reviewer finds no missing named assembly, disconnected/floating part,
  unintended intersection, inverted wheel, wrong axle, implausible scale, or
  collision proxy extending outside its documented conservative allowance.
- [x] Minimum/mid/maximum articulation views remain mechanically coherent. A
  semantic name or a colored box without the corresponding visible assembly
  cannot pass.
- [x] Cleaning-head front, side, and three-quarter detail views distinguish the
  rigid carrier from the brush depth and bristle/tuft direction at actual
  runtime resolution; color alone cannot satisfy the distinction.

### R1 Current-Digest Implementer Review — 2026-07-17

The fresh Genesis 1.2.2 portfolio contains 24 hash-bound `1200 x 900` outputs
for robot-description SHA-256
`ff29b5770e46e85ce21c118d242cd0ce9d9a6bc75d698d60e25c556ea37485b9`.
The implementer opened every output at original detail. The canonical views,
normal, semantic, edge, collision-only and collision-overlay passes show the
complete assembly and aligned conservative collision geometry. Minimum,
midpoint and maximum reach remain fully framed; yaw detail remains coherent;
and the front, side and three-quarter head views distinguish the rigid carrier
from the visible tuft depth and direction. No missing, floating, inverted or
unintentionally intersecting assembly was observed.

The manifest SHA-256 is
`e8268b1ad5c2334f02635cc8762d6086e5518cdaa8ad829c1a70c99d05339d95`.
This is the required implementing-agent review, not the separate fresh-context
or human acceptance required by Execution Rule 7.

### R1 Product-Owner Acceptance — 2026-07-17

The product owner accepted R1 from audited code revision
`4e5d02036969d3e0304746b724779f58b0709929` on `origin/main`. The local
acceptance command completed successfully through Genesis 1.2.2 and produced
the single robot preview plus the full 24-output, `1200 x 900` canonical,
articulation and diagnostic portfolio. The robot-description SHA-256 remained
`ff29b5770e46e85ce21c118d242cd0ce9d9a6bc75d698d60e25c556ea37485b9`;
the locally generated path-bound manifest SHA-256 was
`56623e16bc638271e0bdc6f4536a5477b9337fefc05a67b13b6e783ee084ba6e`.

The product owner reviewed the presented current-revision robot preview and
explicitly accepted R1. The full portfolio command took `5:14.91` wall time
and `1,640,452 KiB` peak RSS while it ran concurrently with the R2 motion
review. This acceptance is limited to R1 geometry, attachment, scale, semantic
membership and collision-shape review; it makes no physical-readiness,
sim-to-real or policy-qualification claim.

## R2 — Wheel-Propelled Chassis Motion

### Deliver

- A minimal direct Genesis command that loads the complete `R1` robot on a flat
  collision-bearing plane, settles it, applies bounded targets to the four
  wheel DOFs for several simulation seconds, commands zero speed, and records
  body and wheel state.
- Left/right wheel-pair conversion from desired planar linear/angular velocity
  using the declared wheel radius and track. Targets are bounded by named P0
  speed, acceleration, controller-gain, force/torque, and stop parameters.
- Straight forward, straight reverse, left curve, right curve, and stop cases.
  Turning cases use forward curves; the milestone does not require or claim
  zero-radius turning.
- A rendered motion sequence for each case showing start, intermediate, command
  release, and settled poses from a fixed world camera. Wheel rotation and body
  displacement must both be visible.

After scene reset/initial placement, the qualifying path must not call a free
base pose or velocity setter. Wheel-joint controller targets and rigid contact
must cause all accepted displacement and heading change.

### Acceptance

Use a `0.01 s` simulation step and seed `41` unless the implementation records
and justifies a smaller stable step. Measure after an initial settle period:

- [x] A `0.20 m/s` straight target held for `2.0 s` produces `0.25-0.55 m`
  forward displacement, less than `0.05 m` lateral drift, and less than
  `0.10 rad` absolute heading error.
- [x] The equivalent reverse case produces negative longitudinal displacement
  with magnitude within 25% of the forward case and the same drift/heading
  bounds.
- [x] `0.15 m/s`, `+0.30 rad/s` and `0.15 m/s`, `-0.30 rad/s` targets held for
  `2.0 s` each produce the matching yaw sign, `0.35-0.85 rad` absolute heading
  change, and at least `0.15 m` planar displacement.
- [x] After wheel targets become zero, chassis planar speed falls below
  `0.02 m/s` within `1.0 s` and additional travel remains below `0.10 m`.
- [x] During steady travel at least three wheels retain ground contact, every
  driven wheel records contact during the case, the chassis does not contact
  the ground, and no body penetrates or tunnels through the plane.
- [x] Chassis roll and pitch remain within `10 deg` and settled body height
  remains within `0.03 m` of its post-settle reference.
- [x] Repeating a case with the same seed and revisions reproduces final planar
  pose within `1e-4 m` and `1e-4 rad` on the named reference runner.
- [x] Code inspection and an instrumented guard prove no qualifying post-reset
  free-base pose/velocity write occurs.

If the numbers fail, tune or repair the robot mass/inertia, wheel geometry,
joint axes, contact/friction, controller gains, force bounds, timestep, or
initial pose. Do not relax the case into direct base motion.

### R2 Implementation Evidence — 2026-07-15

`m3-r2-wheel-v1` uses the complete free articulated robot, seed `41`, a
`0.01 s` step, `0.10 m` wheel radius, `0.55 m` track, `0.42 m` wheelbase,
`0.30` wheel/ground friction, `20` velocity gain, `35 N*m` torque limit, a
`10 rad/s²` target ramp, and a versioned `1.50` estimated skid-steer yaw gain.
That gain compensates the P0 contact model's observed turning response; it is
not a claim of calibrated physical tyre behavior. The evaluator holds the
non-drive joints through Genesis position controllers and drives only the four
wheel joints after reset. The instrumented Genesis test rejects any accepted
path that calls free-base or direct joint-state setters after reset.

The executable review command is:

```bash
uv run python scripts/robot/evaluate_genesis_wheel_motion.py \
  --output-dir /tmp/m3-r2-wheel-motion
```

The generated Pydantic manifest and sixteen hash-bound frames record:

- forward `0.400 m` and reverse `-0.401 m` longitudinal travel, with less than
  `0.001 m` lateral drift and less than `0.001 rad` heading error;
- left/right curve heading changes of `+0.371 rad` and `-0.375 rad`, with
  `0.304 m` and `0.307 m` planar travel;
- settled planar speeds below `0.000023 m/s`, post-release travel below
  `0.025 m`, four geometrically supported wheels during steady travel, force
  contact observed at every wheel, no chassis contact, and less than
  `0.0014 m` maximum wheel-contact penetration;
- exact repeated final planar pose/yaw on the named local CPU runner, inside
  the `1e-4` replay bounds.

The implementer opened the actual start, intermediate, command-release, and
settled renders at original resolution. They show chassis displacement,
matching curve direction, wheel-marker rotation, the intentional
cleaning-head camera, and no unapproved chassis equipment-deck slab. The
manifest remains `PENDING_VISUAL_INSPECTION`: under this task's review rule, a
fresh agent context or human reviewer must accept the batch after merge.

R2 holds `mast_yaw` at zero throughout mobility. R1's minimum/mid/maximum
review poses demonstrate only the yaw transform through assigned inspection
poses. Time-progressive servo actuation, measured convergence, stopping, and
failure behavior remain R3 work and must not be inferred from either R1 or R2.

### R2 Current-Digest Implementer Review — 2026-07-17

The current `m3-r2-wheel-v1` run retains the `0.01 s` control step and uses two
rigid solver substeps. Forward and reverse displacement are `0.392561 m` and
`-0.405725 m`; left and right curves travel `0.300222 m` and `0.300545 m` with
heading changes of `+0.502711 rad` and `-0.504249 rad`. Every case retains all
four wheel contacts, observes no chassis contact, settles below
`0.005177 m/s`, and travels no more than `0.023280 m` after release. Fixed-seed
replay has exactly zero planar and yaw error on the named local CPU runner.

The implementer opened all sixteen start, intermediate, release and settled
frames at original detail. They visibly show the signed translations and
curves, wheel-marker rotation, stable body attitude and an attached complete
assembly. The manifest SHA-256 is
`29c495b8a9bc89b23de461a479adfd3ac3e265c8aaa59c4e1eab753518c299c7`.
The measured command took `19.47 s` wall time and `1.036 GB` peak RSS. As with
R1, independent fresh-context or human acceptance remains required.

### R2 Product-Owner Acceptance — 2026-07-17

The product owner accepted R2 from audited code revision
`4e5d02036969d3e0304746b724779f58b0709929` after reviewing the current
four-case playback in forward, reverse, left-curve and right-curve order. The
local Genesis rigid-contact run used seed `41`, reported
`suite_numeric_acceptance_pass = true` and
`fixed_seed_replay_pass = true`, and identified the propulsion source as the
four wheel-joint velocity controllers. Its generated manifest SHA-256 was
`165ceb8903501fc1a5bb5ec29bf0a8d759cef53a5b9b3c4973d964dd11891c99`.

The local command completed in `2:07.87` wall time with `997,780 KiB` peak RSS
while the heavier R1 portfolio render ran concurrently. The product owner
explicitly accepted R2. This accepts the bounded Genesis wheel/contact model;
it does not claim calibrated tyre behavior, physical readiness or sim-to-real
validity.

## R3 — Time-Progressive Stabilizer And Mast Motion

### Deliver

- A minimal direct Genesis command that loads the complete robot, settles and
  stops the chassis, deploys both visible stabilizers, and drives mast yaw,
  elevation, extension, and retraction with Genesis joint controllers.
- Bounded target profiles with named velocity, gain/damping, force, tolerance,
  timeout, and stop behavior. Controller targets persist across simulation
  steps; state is sampled throughout the trajectory.
- Fixed-camera motion sequences plus minimum/mid/maximum detail views showing
  the stabilizer linkage/feet, yaw base, trunnion/elevation mechanism, nested
  mast stages, head, and their active collision shapes.
- A local interactive Genesis console that lets the product owner drive the
  chassis, enter mast mode, yaw left/right, raise/lower, extend/retract, park
  the assembly, return to mobility, stop and quit through runtime-authorized
  controller commands.

### Acceptance

- [x] Left and right stabilizers move from retracted to deployed over at least
  `0.5 s`, remain visibly attached, bring their feet into the declared support
  pose, and report their actual contact state.
- [x] Yaw, elevation, and extension each produce at least 20 monotonically
  progressing non-terminal samples before reaching target; no accepted axis
  reaches its requested endpoint in the first simulation step.
- [x] Each axis reaches within `0.01 rad` for revolute joints or `0.01 m` for
  prismatic joints, remains inside its URDF limit, settles below the declared
  residual joint-speed bound, and retracts without teleporting.
- [x] The full robot remains within `5 deg` roll/pitch and `0.02 m` base drift
  during the nominal articulation sequence. These are P0 controller checks,
  not M4 physical stability claims.
- [x] The visible actuator depiction, mast stages, brush, camera, stabilizers,
  and collision overlay remain attached and free of unintended self-
  intersection through minimum/mid/maximum poses.
- [x] Stop, timeout, and out-of-limit cases cease persistent actuation and
  retain a valid finite Genesis state.
- [x] Code inspection and an instrumented guard prove that post-reset direct
  joint-position assignment is not used by an accepted trajectory.
- [ ] The product owner runs `just control-genesis` with the viewer, manually
  drives and steers, enters mast mode, exercises both yaw directions plus
  elevation and extension, returns to mobility, and confirms stop/quit leave
  the robot in a safe held state.

### R3 Implementation Evidence — 2026-07-15

`m3-r3-articulation-v1` uses one reusable complete-robot Genesis scene, seed
`41`, and a `0.01 s` step. It stops all four wheel controllers, deploys the two
stabilizers together, and drives yaw, elevation, and the four-stage extension
group only through persistent Genesis position-controller targets. Every axis
declares a semantic limit, target velocity, proportional gain, damping gain,
force ceiling, completion tolerance, residual-speed bound, hard-limit target
margin, timeout, and measured hold behavior. The extension controller maps one
`0-5 m` semantic coordinate equally onto four `0-1.25 m` joints.

The executable review command is:

```bash
PYOPENGL_PLATFORM=egl uv run python \
  scripts/robot/evaluate_genesis_articulation_motion.py \
  --output-dir /tmp/m3-r3-articulation-motion
```

The command builds one reusable full-physics scene for the complete ordered
deploy/yaw/elevate/extend/retract/home sequence and failure cases, then one
fixed collision-only review scene for minimum/midpoint/maximum overlays. It
records sampled state, contact, stability metrics, controller parameters, the
robot-description digest, and hash-bound fixed-world wide/detail frames.
The focused Genesis test additionally patches every direct rigid pose,
velocity, and joint-position setter and fails if an accepted post-reset path
uses one. A follow-up implementation audit also checks every underlying URDF
joint limit independently rather than accepting only the summed extension or
averaged stabilizer coordinate. Stop, timeout, and rejection results retain
the measured per-joint hold targets that replaced the previous persistent
command, and failure acceptance checks those targets and all sampled physical
state for finite values before applying the axis-specific residual-speed bound.

The fixed-seed local CPU result records:

- bilateral support contact after `0.75 s` and 74 progressive nonterminal
  samples at the paired stabilizer coordinate;
- yaw `0.5984 rad` after 224 progressive samples, elevation `0.3031 rad`
  after 159, and extension `4.992 m` after 838, all inside the `0.01` terminal
  tolerance and their declared residual-speed bounds;
- controller-backed full retraction and return of elevation, yaw, and both
  supports, with no endpoint assignment;
- `0.00170 m` maximum base drift, `0.00062 rad` maximum absolute roll, and
  `0.0142 rad` maximum absolute pitch through the complete sequence; and
- finite held states for an explicit stop, a `0.05 s` timeout, and a rejected
  `5.1 m` out-of-limit extension request. The rejected case issues no target
  samples and settles at `0.00081 m` extension.

Controller tuning remains inside the URDF force ceilings. Higher stiffness and
damping remove gravity-loaded steady-state error; they do not increase the
declared servo/linear-axis force limits. A `0.08 m` stabilizer target is the
declared support pose: it takes more than `0.5 s` at the bounded target rate and
places both feet in reported Genesis contact without driving toward the
unneeded `0.30 m` hard limit. The first telescopic-stage root and inset
collision proxy preserve `1.50 m` contracted and `6.50 m` fully extended reach
while clearing the trunnion through its sweep.

The actuator body and rod remain an intentionally uncalibrated visual
depiction. They have no collision shapes because contact between that open
two-piece depiction and the independently controlled boom previously injected
false mast forces. This does not claim a closed linkage, stroke-to-angle map,
or actuator-load fidelity.

The follow-up acceptance pass opened all 47 hash-bound frames at their original
`960 x 720` resolution and accepted the batch for R3. The wide sequence shows
progressive yaw, elevation, four-stage extension to the full pose, and the
reverse path. The low support pair shows both feet emerge from the chassis into
the contact pose and disappear back into the retracted envelope. The
minimum/midpoint/maximum collision-only views and overlays stay aligned with
the represented rigid assemblies; the head, intentional cleaning-head camera,
brush visualization, mast stages, yaw base, and support geometry remain
attached without a visible gap or unintended intersection. The actuator
depiction is absent from the collision-only view by design because it is
visual-only.

This review is bound to robot-description SHA-256
`9f1dc9295b4a4bc139dc6347c67f1552d425817217642d7cf56a3d00ace85bca`,
parameter revision `m3-r3-articulation-v1`, manifest SHA-256
`3dddd76798a320acc8a3c620d9eac4c6226adcc50c865ff6b03ab2050ee0a3af`, and
ordered frame-set SHA-256
`36ea50d69bdf3c82b46752565056e3411058ed15386b99b5f93ccb5c95247c5a`.
The generated manifest intentionally starts as `PENDING_VISUAL_INSPECTION`;
this digest-bound review record is the acceptance decision. Any robot,
parameter, manifest, or frame digest change invalidates it and requires a new
review.

Review revision v13 completed both bounded recovery cycles, but reacquiring at
the first sample above `2 mm` left insufficient flex margin: the resumed stroke
fell to `1.771 mm` and `1.376 mm` before the budget terminated. The failed MP4
SHA-256 is `c345148344f461bdcf142e564bfc79ae2586b6084c4de4ec0a9b3517b767de93`.
Acquisition and recovery now target `10 mm` nominal compression, centered in
the unchanged `2-20 mm` band; cleaning still accepts any in-band value. R6
remains open pending a passing recording and human review.

Review revision v14 progressed through acquisition and loss recovery, then
failed closed at `20.204 mm` compression during a tangent correction. The
unchanged maximum is `20 mm`; its MP4 SHA-256 is
`86e6fb98bcd33d8426d42e135706446dd9c8c51a3240294cc577927e04514d0f`.
Review revision v15 proved that reacting only after the `20 mm` hard ceiling is
too late: its recovery disabled water and backed away by the complete `20 mm`
release budget, but the compliant brush had not relaxed to `10 mm`. The failed
MP4 SHA-256 is
`9e7d1a5b6e7c72990432b7405d99cc02c3a4f91faa71e3ffd29f05ab56ba31f8`.
Contact motion now samples feedback at no more than `50 mm` Cartesian intervals
and regulates outside a soft `5-15 mm` band before reaching the unchanged
`2-20 mm` hard limits. Water-off release remains in guarded `5 mm` steps, with
a `60 mm` distance budget to accommodate compliant relaxation; a hard-limit
sample still pauses rather than being retroactively accepted. R6 remains open.

Review revision v16 kept every sampled peak below the hard ceiling (maximum
`16.066 mm`), completed the first panel, and safely transitioned to the second.
It paused when compliant reacquisition reached `9.276 mm` at the geometric
contact target but the executor required exactly `10 mm`. Its failed MP4
SHA-256 is
`8a0e9b0cfa009f86b86038a07435b8639e8934f79ad8279999eca216985036bd`.
The `10 mm` setpoint now has a `1 mm` arrival tolerance; the hard and soft bands
are unchanged. R6 remains open pending a passing recording and human review.

Review revision v17 later triggered high-contact regulation at `15.366 mm` but
continued all twelve backoff steps toward the nominal `10 mm` setpoint. The
underdamped brush alternated between `14.404 mm` and `16.873 mm` instead of
relaxing monotonically; the failed MP4 SHA-256 is
`aeeca5cf268c7f6f0b63fde8f46371e54e8ca6068a77a171194803b97e8b0047`.
High-contact recovery now uses hysteresis correctly: it triggers above `15 mm`
and resumes at the first sample at or below `15 mm`. Acquisition and low-contact
recovery still target `10 mm +/- 1 mm`; the `2-20 mm` hard limits are unchanged.

Review v18 re-entered at `14.790 mm`, but the resumed tangent command reached
`15.144 mm`; the next `60 mm` release stayed at `15.593-17.719 mm`. Review v19
added a `0.5 s` hold after each release and exposed a stable `18.386 mm`
deformation plateau instead of relaxation. Their failed MP4 SHA-256 values are
`a03138f623e891aa2d9a8672d069811173770a6db35492dc4e402a91b3038ff0` and
`bde0a4a4a58f75aaf14ff9dec9ccf5a6a40f92a2dd7983584eaecfe5d79b8648`.
The timed-hold contract was removed. High-side recovery now uses the already
guarded panel operation: water off, full `80 mm` backoff in `5 mm` authorized
steps, then reacquire the same waypoint to `10 mm +/- 1 mm`. A command guard
bounds the reset without permitting more than the geometric full-backoff target.
Review v20 held the sampled maximum to `15.366 mm` and moved only toward the
exact backoff pose, but exhausted the twenty-command interpolation/correction
guard before measured arrival. Its failed MP4 SHA-256 is
`50e6f52bac8548cb32d00d3b36e73686bd32a6de9045b24b1a57f4166af0ec95`.
The command-count guard is now 32; the physical target remains the same `80 mm`
backoff and every intermediate/correction command remains clearance checked.

The next remote run cleared the offset carrier and reached compressed contact,
then exposed a contact-control error. A second full Cartesian correction tried
to erase normal brush/mast compliance, ran for `10.8 s` of simulated motion,
and displaced the deployed-support base `27.394 mm`; the unchanged `20 mm`
drift gate paused safely. This is not addressed by relaxing drift or changing
actuator force. Contact execution now uses measured `2-20 mm` brush compression
for facade-normal depth, corrects only pane-tangential error to `5 mm`, and
rechecks measured carrier/mast clearance plus base pose before accepting the
arrival. R6 remains open pending a new motion-backed recording and human review.

The next run failed closed on an impossible `0.332357 m` compression because
the runtime metric compared exposed-particle world depth to the rest sample.
Normal head translation was therefore counted as brush deformation.
`m3-r4-pbd-brush-v3` measures particle depth in the measured moving/rotating
`cleaning_head` frame. Its regression preserves zero compression under rigid
translation and yaw, then reports a `10 mm` local bristle deflection as
`10 mm`. R6 remains open pending a new remote recording and human review.

The subsequent run measured a plausible `21.688 mm` compression, `1.688 mm`
above the unchanged limit, because the workflow continued to the nominal
contact endpoint. Contact acquisition now uses at-most `5 mm` approach steps
and stops at the first `2-20 mm` compression sample whose tangential error and
measured clearance/base checks pass. The threshold is not widened. R6 remains
open pending a new motion-backed recording and human review.

The next run reached `CLEANING` and completed 11 cleaning mast commands before
the unchanged gate paused at `20.586 mm`, `0.586 mm` above maximum. Its fine
acquisition had succeeded; the cleaning path then restored the nominal facade-
normal contact coordinate instead of retaining the first accepted compression
depth. The executor now locks that normal coordinate for the panel, varies only
pane-tangent coordinates during strokes, and treats lost or unavailable
compression as a fail-closed condition rather than a reason to push normally.
R6 remains open pending a new motion-backed recording and human review.

Review revision v10 subsequently closed the geometric contact fall-through and
failed in `ACQUIRING_CONTACT`: the nominal target still had sub-`2 mm`
compression, while the measured flexible head had `34.169 mm` tracking error
including `66.733 mm` pane-tangent error. Because the gate observed this before
the next command, the workflow paused instead of reaching its existing post-
arrival correction path. Pre-command contact `TRACKING_ERROR` now queues that
same bounded tangent-only correction and submits it to `authorize_correction`.
Facade-normal error remains owned by compression and is not corrected through
the glass plane. R6 remains open pending a passing recording and human review.

Review revision v11 reached the 512-advance ceiling in `ACQUIRING_CONTACT`
after 510 successful mast commands. One completed tangent correction had
sub-`2 mm` compression, remained pending, and was replayed rather than allowing
the next guarded normal step. The episode emitted no cleaning result; its MP4
SHA-256 is `db025578d01d25030c52c6d4f331599a184dbfcb7fe6f03f8369cd69a7253fe2`.
The workflow now separates command-space from desired measured-contact
coordinates, clears the completed correction, and persists only its bounded
tangent offset while normal acquisition advances. A deterministic regression
reaches valid `10 mm` contact on the next step. No new motion-backed acceptance
is claimed, and R6 remains open.

Review revision v12 reached `CLEANING`, then paused on `1.771 mm` compression
after the second cleaning command. The unchanged minimum is `2 mm`; its failed
MP4 SHA-256 is
`3bad41999c298426424d9efb563d5e2efb3895afdded6ecdc5ace7969f16ad82`.
The policy now treats bounded contact loss as recoverable flex: it disables
water, retains the same waypoint and tangent compensation, reacquires in `5 mm`
normal steps, and resumes only on valid measured contact. Two failed recovery
cycles remain terminal. R6 is still open pending a passing recording and human
review.

### R3 Product-Owner Acceptance — 2026-07-17

The product owner explicitly accepted R3 after reviewing the current
full-physics articulation playback. The local run used Genesis 1.2.2, seed
`41`, robot-description SHA-256
`ff29b5770e46e85ce21c118d242cd0ce9d9a6bc75d698d60e25c556ea37485b9`
and controller revision `m3-r3-articulation-v1`. Its manifest reported
`suite_numeric_acceptance_pass = true` and identified the command source as
persistent bounded position targets with no state assignment. The generated
manifest SHA-256 was
`c9f515e06a14a73f330ca18e2e543406b238ca791ae75893e9bf8b25c638c57d`.

The reviewed sequence deploys the stabilizers, drives mast yaw to
`0.598049 rad`, raises elevation to `0.302533 rad`, extends to `4.990992 m`,
then retracts and returns the axes home. Maximum base drift was `0.009141 m`,
maximum absolute roll was `0.001064 rad`, and maximum absolute pitch was
`0.016343 rad`. The command completed in `1:35.93` wall time with
`1,250,556 KiB` peak RSS. The acceptance covers this controller-backed R3
sequence; the separate R1 portfolio demonstrates the mast-yaw joint's left and
right visual limit poses.

### R3 Interactive Manual-Control Extension — Awaiting Product-Owner Test

The product owner added interactive local control as the final R3 acceptance
criterion after the controller-backed mechanism review. Run:

```bash
just control-genesis
```

The focused Genesis viewer owns the controls. The manual session disables
Genesis's conflicting keyboard/help plugin before installing the robot
bindings; mouse camera navigation remains available. In `MOBILITY`, `W/S`
apply full bounded forward/reverse speed only while held, `A/D` apply bounded
left/right steering only while held, `C` straightens and `M` stops the chassis
before entering mast operation. Releasing every drive key commands zero on
the next control cycle; opposed keys fail closed to zero. In `MAST_OPERATION`,
holding Left/Right repeatedly advances yaw, holding Up/Down repeatedly raises
or lowers, holding Page Up/Page Down repeatedly extends or retracts, and
releasing the key installs a zero-velocity hold on the next control cycle.
Viewer mast motion uses a runtime-authorized simulator-neutral velocity command
whose accepted axis bounds match the R3 controller; it does not chain
synchronous settle-at-every-waypoint position commands. Mobility and mast modes
both advance five `0.01 s` Genesis steps per `0.05 s` viewer control cycle.
`0` returns to the
supported operating home, and `V` contracts and parks the mast, retracts the
supports and returns to mobility. `Space` or `X` stops/holds; `Q`, Escape,
Ctrl-C and errors use the common halt boundary before closing Genesis.

The headless TTY diagnostic retains `J/L`, `I/K`, and `U/O` because terminal
escape-sequence handling is intentionally separate from the visible viewer
acceptance controls.

Targets are clamped to the accepted R2/R3 bounds. Chassis and mast actuation
remain mutually exclusive. The console uses `RuntimeController` and the R5
Genesis adapter; it does not write the free base or assign joint positions.
The implementation agent's headless TTY smoke run completed
`MOBILITY -> STABILIZING -> MAST_OPERATION -> STABILIZING -> MOBILITY`,
executed positive and negative yaw, elevation and extension requests, then
drove and stopped with every runtime command reporting `SUCCEEDED`. This is
implementation evidence only; the checkbox remains open until the product
owner uses the viewer and accepts the interaction.

The focused-window correction was exercised against a real Genesis viewer
created under a virtual X display on 2026-07-18. Viewer press/release events
for `W`, `A`, `M`, `J`, `L`, `I`, Space, and `Q` produced exactly the queued
robot actions, including the formerly protected Genesis `I` shortcut. This
proves viewer input ownership and callback delivery, not the outstanding human
visual/manual acceptance.

The initial hold-driven mast implementation incorrectly translated a held key
into consecutive synchronous position commands, each of which required the
axis to settle below its terminal residual-speed bound. A product-owner run
reached `-0.798700 rad` but timed out at `0.023540 rad/s` while requesting the
next `-0.8 rad` waypoint. The corrected viewer path uses a persistent bounded
mast-velocity command and a zero-velocity release hold; the terminal position
command and its unchanged residual-speed requirement remain reserved for
operating-home and mobility-park completion. A full-physics seed-`41`
regression crossed the former failure point, released at `-0.900048 rad`, held
in `MAST_OPERATION`, and recorded zero Genesis faults. The same correction
removed the mast-mode one-step-per-cycle pacing error described above.

## R4 — Low-Resolution Compliant Brush

### Deliver

- Keep the URDF cleaning-head carrier/backing rigid. Add exactly one separate
  coarse volumetric `gs.materials.PBD.Elastic` brush entity shaped to the
  visible brush footprint. Do not create a rigid body, joint, or soft entity per
  bristle.
- After the Genesis scene is built, attach only the brush's backing-layer PBD
  particles to the rigid `cleaning_head` link with the pinned PBD rigid-link
  attachment API. The exposed particles remain free to compress and recover.
- Use the default rigid-PBD coupling path in the pinned Genesis version. Record
  particle size/count, compliance/relaxation, friction, density, solver
  iterations, attachment indices/rule, and brush rest transform with the robot
  revision.
- A minimal direct Genesis contact case that moves the articulated head toward
  a fixed pane, compresses the brush without allowing the rigid carrier to hit
  the pane, holds briefly, retreats, and observes recovery.
- Detail renders and an ordered motion sequence showing the visible tufted
  surface, PBD particle/contact overlay, attached backing layer, compression,
  maximum accepted deflection, and release.
- A recorded `soft_contact` versus otherwise identical `visual_only` benchmark
  on the named CPU runner. Drive/navigation-only scenes may select
  `visual_only`; cleaning/contact evidence must select `soft_contact`.

### Initial Performance Bound

The first P0 representation uses one brush entity with at most 500 PBD
particles per robot. Start with particle spacing no finer than `0.015 m` and the
minimum constraint iterations that meet the contact/recovery checks. Finer
resolution or additional soft entities require evidence that the acceptance
failure cannot be fixed through shape, attachment, compliance, damping, or
contact parameters.

For one robot and one fixed pane on the documented CPU/EGL runner, compare 1,000
post-warm-up simulation steps in separate fresh processes using identical
timestep, renderer state, robot pose, runner identity, and warm-up count.
`soft_contact` must keep median step time at or below `0.030 s` and add no more
than `128 MiB` peak resident memory relative to `visual_only`. The benchmark
also reports the diagnostic step-time ratio, raw times, particle count, and
runner identity rather than asserting that “soft” is inexpensive. The absolute
CPU bound replaces the infeasible `1.5x` relative bound: the approximately
`1 ms` rigid-only baseline made fixed PBD solver-family overhead dominate that
ratio even when the soft scene remained inside the accepted P0 CPU budget.

### Acceptance

- [x] The runtime head visibly contains a brush face with depth and tuft/bristle
  direction, backed by a distinct rigid carrier; it is not a renamed blue box.
- [x] Exactly one PBD elastic brush entity exists in `soft_contact`, contains no
  more than 500 particles, and has only its backing layer attached to the
  `cleaning_head` rigid link.
- [x] A controlled facade-normal approach compresses the brush by
  `0.002-0.020 m` while the rigid carrier maintains at least `0.002 m` pane
  clearance and no particle passes through the pane.
- [x] During a `0.5 s` hold the brush stays finite and attached without particle
  explosion, detachment, or unbounded creep. Within `1.0 s` after retreat, its
  mean exposed-face position returns within `0.002 m` of the pre-contact rest
  position.
- [x] The head, mast, and base remain inside the existing R3 drift/attitude
  bounds during the nominal contact case. This is a numerical/contact check,
  not calibrated brush-force or glass-cleaning evidence.
- [x] Visual review opens the actual runtime surface and PBD/contact overlays at
  full detail and confirms compression/recovery rather than inferring them from
  a final scalar.
- [x] The fixed benchmark passes the particle, step-time, and memory bounds.
  Navigation-only `visual_only` runs are labelled and cannot satisfy this batch
  or any later cleaning-contact criterion.

If PBD cannot meet both the contact and compute bounds, keep the failure
evidence and request a representation decision. Do not silently increase
particle density, model individual bristles, relabel a rigid spring as soft
material, or remove compliance from cleaning evidence.

### R4 Accepted Pinned-PBD Result — 2026-07-15

R3E was deliberately skipped during R4 and was implemented later as its own
direct mechanics batch. R4 uses the pinned default rigid-PBD coupler,
one volumetric `PBD.Elastic` box attached to the rigid `cleaning_head`, and no
per-bristle entities. The accepted `0.050 m` particle spacing produces 76
particles, attaches 33 backing-layer particles, and leaves 40 exposed-face
particles free. Four stretch, one bending, and two volume iterations preserve
the contact behavior while remaining well below the 500-particle ceiling.

The fixed-seed full-physics contact case measures `0.013388 m` compression,
`0.00000095 m` recovery error after `1.0 s`, `0.096966 m` minimum rigid-carrier
clearance, `0.024999 m` particle-to-pane margin, and `0.000441 m` maximum
backing-layer attachment error. Every sampled value remains finite and the
complete robot remains inside the existing R3 chassis drift and attitude
bounds. These are simulation contact/stability checks, not calibrated force,
brush wear, water transport, dirt removal, or glass-cleaning-quality claims.

The paired fresh-process benchmark passes on runner
`maksym-Latitude-5410 | x86_64 | Linux-6.17.0-35-generic`:

- otherwise-identical `visual_only`: 1,000 post-warm-up steps at `0.000775 s`
  median step time;
- 76-particle `soft_contact`: 1,000 steps at `0.010519 s` median, or a reported
  diagnostic ratio of approximately `13.57x`; and
- `soft_contact` adds `1.688 MiB` scene peak RSS, below the `128 MiB` bound.

The implementing-agent visual pass opened the three `960 x 720` raw Genesis
frames individually at original detail. The rest, compressed hold, and recovered
states show the native PBD particles at the rigid-carrier/pane interface without
the prior skinned-surface or debug-overlay artifacts. The smaller glyph scale is
visualization-only; PBD particle spacing and contact radius are unchanged. The
focused reproducer now emits the contact manifest, all three frame hashes, the
two raw benchmark results, and the paired benchmark manifest in one invocation:

```bash
PYOPENGL_PLATFORM=egl uv run python \
  scripts/robot/demonstrate_genesis_robot_brush.py \
  --output-dir /tmp/m3-r4-brush
```

## R5 — Runtime Binding To The Working Controllers

### Deliver

- Replace `GenesisEnvironment.execute_drive()` free-base writes with persistent
  wheel-controller targets derived from the runtime drive command.
- Replace one-step `execute_mast()` endpoint assignment with the accepted
  bounded mast/stabilizer controller and measured completion/failure outcome.
- Materialize the recorded brush capability mode. Cleaning execution requests
  `soft_contact`; drive/navigation-only execution may request `visual_only`.
  The selected mode and brush revision remain observable without exposing PBD
  particles to policy code.
- Extend existing simulator-neutral observations only where R2-R4 demonstrated
  a required measured field. Do not expose Genesis-local indexes.
- Preserve M2 authority, physical-mode separation, watchdog, pause, stop,
  fault, and E-stop behavior.

### Acceptance

- [x] The exact R2-R4 cases pass through existing runtime commands and the
  recorded brush capability mode; their body/joint/contact trajectories agree
  with the direct demonstrations within the declared controller tolerances.
- [x] Driving is rejected outside `MOBILITY`; mast/stabilizer motion is rejected
  outside its authorized mode; chassis and mast persistent actuation never
  overlap.
- [x] Stop, pause, watchdog expiry, fault, and E-stop send zero/hold controller
  targets and the measured robot reaches the documented safe outcome.
- [x] Mock/unit tests remain useful for authority failures, but only real
  Genesis state closes successful movement cases.

### R5 Implemented Runtime-Binding Result — 2026-07-16

The Genesis adapter now installs persistent wheel-velocity targets derived from
the simulator-neutral drive command. Each Genesis step applies the accepted
`m3-r2-wheel-v2` acceleration ramp and parked-assembly damping; no accepted
post-reset path writes the free
base, rigid pose, velocity state, or joint position. Fresh mobility execution
uses the accepted R2 parked-assembly controller. Before accepting a wheel
target, the adapter also verifies the measured yaw, elevation, contracted mast,
retracted supports, and elevated-camera pose against the recorded mobility
hold. This measured check supplements, rather than replaces, M2 authorization.

Mast commands switch to `m3-r3-articulation-v1`, zero wheel targets, deploy the
supports, and execute yaw, elevation, and the four extension stages as bounded
multi-step Genesis position servos. Success is returned only after measured
position and residual-speed tolerances are met. A request for the declared
mobility hold reverses the safe order: it contracts the telescopic travel,
restores the `0.26 rad` travel elevation and zero yaw, then retracts both
supports. The fixed-seed runtime test reaches `0.60 rad` yaw, `0.30 rad`
elevation, and `5.00 m` total telescopic travel (the documented `6.50 m` full
reach from the `1.50 m` contracted assembly), then returns every working axis
to its measured mobility pose without endpoint assignment.

The M8 handoff now declares that same complete mobility pose at source: yaw and
extension are zero, elevation is `0.26 rad`, supports and camera extension are
retracted, and all velocities are zero. Genesis applies it once before
registering the scene reset snapshot. M9 therefore consumes the admitted state
unchanged instead of manufacturing an M3-compatible pose after reset.
The residential qualifier and loader share the same scoped parked-assembly
velocity gain of `125`; generic R2 wheel control retains its accepted gains.

`visual_only` now omits the PBD brush entity and solver configuration.
`soft_contact` materializes the accepted 76-particle
`m3-r4-pbd-brush-v3` entity and keeps particle identities inside the Genesis
boundary. Simulator-neutral observations expose only capability mode, revision,
and aggregate compression. The runtime contact case remains within the
`0.002-0.020 m` compression bound and returns within `0.002 m` of rest.

At seed 41 and a `0.01 s` step, the focused real-Genesis R5 module passes 11
cases. Forward, reverse, left-curve, and right-curve commands use the original
R2 command/stop durations and settled displacement/yaw bounds. The full mast
out-and-return path, brush compression/recovery, R2 speed-limit rejection, and
pause/watchdog/fault/E-stop paths all pass while direct post-reset state setters
are patched to fail. Safe actions leave desired wheel targets at zero and
settled planar speed below `0.02 m/s`; pause holds all measured mast/support
coordinates within `0.005` of their pre-pause values. The simulator-neutral
authority, lifecycle, and import-boundary regression selection passes 54 tests.

This proves the original rigid R5 binding only. Because R3E was deliberately
skipped when R4 and R5 were implemented, it does not satisfy the complete
Milestone 3 dependency graph. R5E below reopens the runtime robot before R6.
No result here is model-backed policy qualification, physical calibration,
elastic-boom integration evidence, or real cleaning-quality evidence.

## R5E — Elastic Runtime And Brush Integration

### Outcome

One full-physics `GenesisEnvironment` owns the mobile chassis, R3 yaw/elevation/
extension and stabilizer controllers, passive load-dependent mast deformation,
the rigid cleaning head, and the R4 PBD brush. Extension remains one semantic
runtime coordinate. The head and brush follow the elastic state mechanically;
runtime and policy receive aggregate deflection state and structured faults
without Genesis-local indexes.

### Deliver

- Add a fixed-topology passive two-axis elastic reduction to the articulated
  robot. R3 extension must progress continuously inside the existing scene;
  changing extension may update passive parameters but may not rebuild the
  scene, swap robots, assign elastic coordinates, or teleport the head.
- Derive extension-dependent stiffness from Decision 0009's overlap-aware beam
  reference. Record the reduced mapping and its error against contracted,
  intermediate, and full-reach direct R3E cases.
- Represent the quoted `5 kg` mechanical internal-cable mast, not the `1.5 kg`
  unpowered reference, in the integrated robot. Use `2.0 mm` estimated carbon
  tube walls (`2.630 kg` material) and retain the remaining `2.370 kg` as
  distributed cable, drum, guide, collar, and fitting allowance inside the
  existing five tube-link inertials. The powered prismatic joints abstract the
  extension drive and cable transmission; do not add visible ballast shapes.
- Keep R3 yaw, elevation, extension, support, stop, timeout, and limit behavior
  within their accepted controller bounds after adding passive DOFs.
  The two stabilizer roots sit at `+0.30 m` on the front chassis, inside the
  shell when retracted and ahead of the wheel contact line when deployed. The
  earlier `+0.05 m` placement could not react the quoted `5 kg` full-reach
  overturning moment once artificial telescope self-collision was removed.
  Their `0.305 rad` downward angle and `0.285 m` support target provide about
  `0.086 m` vertical reach while adding about `0.192 m` forward and lateral
  reach; the older `0.848 rad`, `0.08 m` path reached the ground but did not
  create a useful forward support polygon.
- Attach the existing R4 PBD backing particles to the elastic descendant
  `cleaning_head`. The combined contact case must transmit actual Genesis
  rigid-PBD reaction through the head and produce finite passive mast response;
  a separately injected proxy contact force cannot close this gate.
- Extend `SimulationObservation` with revisioned, simulator-neutral deflection,
  curvature, residual-speed, validity, and fault fields. Missing, non-finite,
  excessive, or non-recovering state fails closed for extended-mast contact and
  cannot count as successful cleaning.
- Confirm excessive deflection continuously for `0.25 s` before latching its
  fault so bounded deployment overshoot can damp naturally. Non-finite mechanics
  remains an immediate fault; the confirmation window is simulation-time based
  and cannot be extended by wall-clock delay.
- Preserve chassis/mast mutual exclusion and make stop, pause, watchdog, fault,
  and E-stop hold/zero the active controllers without freezing elastic state.
- Record the integrated timestep, solver cost, entity/DOF/particle counts, and
  fixed-seed render/state evidence. Do not reuse standalone R3E or R4 images as
  proof of the combined mechanism.

### Acceptance

- [x] The same runtime entity performs the accepted R3 out-and-return sequence
  while its passive elastic coordinates are guarded against direct position or
  velocity assignment.
- [x] At `0`, `2.5`, and `5.0 m` semantic extension, gravity/head response is
  finite and the reduced static response remains within `20%` of the
  overlap-aware `2.0 mm` powered-mast beam reference for the represented
  `5 kg` mass/load case.
- [x] The full-reach named lateral/hose load case bends in both transverse axes,
  stays below the versioned deflection/curvature bounds, and recovers within
  `0.010 m` and `0.010 m/s` of its gravity equilibrium in the bounded time.
- [x] The R4 pane approach compresses the 76-particle brush by
  `0.002-0.020 m`, maintains carrier clearance and attachment, measurably loads
  the elastic head, and recovers both brush and mast after retreat.
- [x] Simulator-neutral observations contain no Genesis indexes and a forced
  invalid/excessive/non-recovery condition produces a structured fault, halts
  active motion/water, and prevents a successful result.
- [x] Existing focused R3, R4, and R5 success and meaningful failure cases pass
  at the selected integrated timestep. Any changed tolerance is justified by
  mechanics evidence, not widened to preserve an old result.
- [x] Fresh full-physics overview, mast-base, full-reach, contact, and recovery
  frames are inspected at original resolution and hash-bound to the manifest.

R5E is the missing integration gate. R6 consumes its accepted robot; R6 does
not implement or repair the mechanism.

### R5E Accepted Result — 2026-07-16

The runtime robot now has ten passive elastic coordinates: five fixed stations,
each with two transverse revolute axes, inserted into the same powered
yaw/elevation/four-stage extension tree. The stage-condensation revision is
`m3-r5e-stage-condensation-v1`; it uses a `2.0 mm` carbon-wall estimate and a
`5.0 kg` distributed tube/cable/drive assembly. Genesis runs the integrated
robot at `0.002 s`. Robot-internal self-collision is disabled because the
overlapping telescope stages otherwise create artificial internal contact;
wheel/ground, support/ground, head/pane, and rigid-PBD contacts remain active.

The fixed-seed static cases at `0`, `2.5`, and `5.0 m` pass the `20%` reduced-
beam error bound. At full reach the measured extension is `4.9903 m`, both
supports measure `0.2804 m` with ground contact, chassis translation from the
settled contracted pose is `0.0134 m`, and pitch is `0.0145 rad`. The named
lateral/hose case changes the gravity deflection from
`(0.12729, 0.00000, -0.00177) m` to
`(0.15362, 0.04224, -0.00281) m`; after unloading it returns to
`(0.12698, 0.00051, -0.00177) m`. No elastic fault is present in these frames.

The combined runtime contact uses the same elastic descendant and all 76 R4
particles. A shared `0.099 rad` contact command produces `0.01473 m`
compression in the review scene, inside the `0.002-0.020 m` contract, and
recovers to within `0.00067 m` of rest. The stabilizer timeout is `5.0 s`: the
unchanged `0.12 m/s` deployment needs `2.375 s` merely to reach `0.285 m`, and
the earlier `3.0 s` limit did not consistently leave enough simulated time to
settle against the ground. This changes no velocity, force, target, or
tolerance bound.

The targeted 300-step timing sample has a `5.529 ms` median step with 76 PBD
particles on the recorded CPU runner. The fresh review manifest hash-binds the
overview, full-reach, mast-base, named-load, recovery, and contact frames. The
targeted validation consisted of the dedicated R5E Genesis test, the R3 nominal
stability case, the R4 contact and aggregate predicates, the R5 runtime
out-and-return and soft-contact cases, the runtime command-lifecycle selection,
and the pure robot-geometry selection. Broad `just check`, `just ci`, and the
full 29-minute local suite were deliberately not run.

## R6 — Downstream Motion Reacceptance

### Deliver And Acceptance

- [ ] The M5 single-pane scenario aligns, executes its bounded mast path, and
  makes compliant brush contact before retracting using measured R5E
  trajectories. Its existing coverage and safety evidence remains separate
  from this actuator/contact-execution result.
- [x] The M7 two-window scenario drives the Genesis robot between both approach
  poses and to the safe completion pose using R5E. Every transition reconciles
  to measured body pose, wheel/contact state, and collision result.
- [ ] M5/M7 cannot pass by mutating fake localization, setting the free base,
  assigning mast endpoints, or replaying the old fixture evidence.
- [ ] M8's motion-dependent spawn/route/task gate is unblocked only after the
  accepted R6 robot/controller/brush revision is used in its scene.
- [ ] `just check`, the focused Genesis commands, and `just ci` pass at the
  integrated revision.

### R6 Implementation Evidence — 2026-07-17

The M5 Genesis scenario now selects the R5E robot with five solver substeps,
the accepted default rigid-PBD coupling and all 76 compliant brush particles.
It executes five bounded cleaning passes, keeps measured compression inside
`0.002-0.020 m`, disables water, retracts to `0.0 m` extension and the
`0.08 rad` rest elevation, then proves recovery within `0.002 m` after the
specified one simulated second. The accepted run took `264.57 s` wall time and
`1.063 GB` peak RSS. The paired focused R4 runtime contact/recovery check also
passes; the faster implicit rigid integrator is intentionally limited to
non-PBD mobility scenes because applying it to the coupled brush scene changed
the accepted recovery behavior.

That result used the hand-authored `single_pane.urdf` contact fixture. It did
not resolve or materialize an M8 pane, frame, sill, mullion, reveal, facade, or
house revision, and it emitted no recorded motion sequence. It therefore
remains historical robot/controller integration evidence rather than accepted
M5 execution on the current residential geometry.

### R6 M5 Residential-Geometry Failure — 2026-07-18

The new `render-m5-residential-cleaning` evidence path resolves
`house.window.front.left.pane` from seed `701` of
`dublin-zero-setback-bay`, derives the collidable target from that exact M8
`0.81124 x 0.035 x 1.43 m` box, and materializes 75 surrounding M8
window/facade/roof members as collision-disabled kinematic context. The real
R5E robot and 76-particle brush remain full physics.

The first current-geometry episode fails closed at `0.033434 m` maximum brush
compression, above the unchanged `0.020 m` acceptance limit. The prior fixture
was `0.020 m` thick while the selected M8 pane is `0.035 m` thick. Do not tune
the limit, offset the pane, or relabel this failure as visual acceptance. M5
and the combined R6 gate remain open until the earliest geometry-to-contact
binding is repaired and a new hash-bound recording passes human review.

The corrected exterior recording contains 44 frames at `1200 x 720` and
`10 fps`; its SHA-256 is
`4f830ec961b587a722388c8db35daf19e119605481feb248a20212fbd8c4addb`.
The implementing visual review opened seven evenly distributed frames at
original resolution. The house facade, complete target window assembly, robot,
mast, rigid head, and green compliant particles are visible without clipping
or occlusion. The head remains in a narrow central band rather than visibly
traversing the `0.81124 x 1.43 m` pane. The current provider spans only
`0.18 rad` yaw and `0.20 m` extension, so the abstract planner's coverage value
is not physical swept-coverage evidence for this pane. Both the compression
failure and missing physical coverage must be repaired before rerunning M5.
This is also the evidence separation required by the deterministic mounted-
cleaning contract proposed in [PR #172](https://github.com/MRiabov/robot_cleaner/pull/172):
planned coverage, measured executed coverage, and visual completion are
different claims. The current workflow commands only `cleaning_pass.end` and
then increments `completed_passes`; it does not execute each vertical pass from
`start` to `end`. A completed-pass counter therefore cannot close R6 until the
measured brush path demonstrates the planned sweep on the accepted pane.

The dependent remediation now commands both ends plus deterministic
intermediate pane-local waypoints for every stroke, requires matching measured
yaw/elevation/extension feedback before advancing, and separates planned,
measured executed, and pending visual-completion fields in the review manifest.
The controller also reconciles all requested mast and support axes
simultaneously before returning `SUCCEEDED`; the first remediation render
correctly rejected an earlier per-axis success after later motion disturbed the
terminal pose. The exact M8 house assembly is translated rigidly to the
declared cleaning base; no pane thickness, relative frame/facade transform,
contact limit, or source geometry is changed.

### R6 Top-First M8 Failure — 2026-07-19

The first remote run of the complete top-first policy is retained as failed
evidence. It paused in `ALIGNING_BACKOFF` before water or cleaning contact after
a `0.063587 m` Cartesian correction was rejected against
`house.window.front.left.lintel`. The renderer had not received the exact-scene
clearance profile validated by the analytic preflight and had silently used the
generic field-localization uncertainty defaults. The renderer and preflight now
share the explicit `m5-mounted-clearance-exact-m8-review-v2` profile; the
broader field defaults remain unchanged for runs with real localization and
environmental uncertainty.

The failed recording also showed the green PBD brush remaining at the sill
while the rigid cleaning head rose. In the complete M8 scene, the Genesis
scene-global `cleaning_head` link index differs from its robot-local index. The
runtime attachment incorrectly used the local value; it now uses the global
link index and a regression deliberately makes the two values unequal. These
repairs do not close R6. A new remote run must demonstrate attached brush
motion, guarded top-first coverage, bounded contact, retraction, and a recording
accepted by human review.

The following remote run confirmed the brush remained attached, passed
`ALIGNING_BACKOFF`, and then failed safely in `ACQUIRING_CONTACT`. Its measured
head needed a `0.074391 m` correction; the corrected concentric carrier envelope
intersected `house.window.front.left.frame.top`. The exact recorded coordinates
reproduce the refusal in the analytic gate. The `120 mm` compliant brush path is
unchanged, while the `60 mm` rigid carrier and camera shift `30 mm` toward the
brush's lower edge. That creates `60 mm` of compliant top overhang, and the
predictive OBB represents the same axial offset. The recorded-coordinate replay
passes, but R6 still requires a new motion-backed recording and human review.

The later fine-acquisition run reached `CLEANING`, completed 11 cleaning mast
commands, and failed closed at `20.586 mm` compression. The retained 67-frame
MP4 has SHA-256
`9257c5f2f3b91ccc4563d3e97878b0b520694ba11c6291cfae9001a869f193bd`.
Acquisition no longer overshot, but cleaning restored the nominal facade-normal
coordinate. That coordinate is now locked at the first accepted contact sample
while strokes vary only pane-tangent coordinates. This remains implementation
evidence, not accepted R6 evidence, until a new recording passes and receives
human review.

The M7 Genesis scenario uses the two-substep mobility path and reaches both
window approach poses plus the safe completion pose from measured chassis
motion. Its point controller rotates in place before translation so physical
motion follows the straight segment already accepted by the deterministic
boundary gate. All four wheel contacts remain present, no chassis contact
occurs, and the terminal planar pose remains inside the unchanged `0.08 m`
tolerance. Its accepted run took `53.30 s` wall time and `1.021 GB` peak RSS.
Neither scenario writes the free base, assigns a final mast endpoint, or
mutates fake localization.

For local mechanism development, `just control-genesis` opens the Genesis
viewer with the complete mobility and mast controls documented in the R3
manual-control extension. The original `just drive-genesis` name remains an
alias. Structured runtime evidence is appended to the ignored local
`logs/genesis-drive.jsonl` path. Wall-clock pacing exists only to make the
developer viewer usable; Genesis steps remain the sole source of simulation
progress.

These results make the accepted robot/controller revision available to M8;
they do not themselves execute or accept `M8-FINAL`, and they are deterministic
robotics evidence rather than model-backed policy qualification. The 2026-07-17
product-owner acceptance of R1 and R2 closes those independent review
dependencies, but it does not accept the later-discovered M5/M8 geometry gap.
R6 is reopened for its M5 portion; the M7 motion result remains accepted.

The integrated gate passed on 2026-07-17: `just check` and `just file-size`
passed; `just test-general` passed `443` tests; the lifecycle check reported
exactly one initialization, scene and build; ordinary `just ci-genesis` passed
`49` tests with the long runtime mast out-and-return episode joining the
qualification tier after its cloud wall time exceeded the function budget.
The final `just ci` passed the same `443` general and `49` ordinary Genesis
tests. Exact-topology R2 and R3, the full runtime mast episode, R5E, M5, and M7
remain separately executed qualification evidence rather than being weakened
to fit the ordinary 30-second function budget.

## Required Evidence

Each batch keeps a compact, versioned evidence directory containing:

- exact command, seed, timestep/substeps, Genesis revision, robot-description
  digest, controller parameters, brush/PBD configuration and particle count
  where applicable, initial pose, and contact parameters;
- the required actual Genesis renders or motion sequence;
- measured body/joint/contact values needed by that batch's numeric criteria;
- a concrete implementing-agent visual review and a separate acceptance review;
  and
- the commit/PR that produced the model and evidence.

The final index may reference those batch artifacts. Do not build a new generic
trace or report framework unless the compact batch output cannot express a
specific acceptance value above.

## Required Verification

The first working version of R1-R4 may be exercised directly while it is being
debugged. Before each batch PR is accepted, preserve one small reproducible
entry point with these final command names (arguments may be added but the
behavior may not be replaced by mocks):

```bash
just check
PYOPENGL_PLATFORM=egl uv run python scripts/robot/render_genesis_robot.py \
  --output /tmp/m3-r1/robot.png
PYOPENGL_PLATFORM=egl uv run python scripts/demonstrate_genesis_robot_drive.py \
  --seed 41 --output-dir /tmp/m3-r1/drive
PYOPENGL_PLATFORM=egl uv run python scripts/robot/evaluate_genesis_articulation_motion.py \
  --output-dir /tmp/m3-r3-articulation-motion
PYOPENGL_PLATFORM=egl uv run python scripts/robot/demonstrate_genesis_robot_brush.py \
  --seed 41 --output-dir /tmp/m3-r1/brush
```

R1 requires the render command, R2 adds the drive command, and R3 adds the
articulation command. R4 adds the brush contact/benchmark command. R5 reuses
the same cases through focused Genesis tests; it does not create a parallel
demonstration framework. R6 runs the existing
single-pane command plus the Genesis-backed site-navigation command it owns.
The integrated revision also runs `just ci`.

## Model And Data Work

Not applicable. This is deterministic robot modelling and simulator execution.
Rendered sequences and state samples are verification evidence, not model
training data or model-backed autonomy.

## Open Decisions And Escalation

- Missing source dimensions may be represented by labelled P0 estimates that
  preserve the documented `0.75 m x 0.40 m` chassis envelope and known
  attachment relationships. Do not invent production-CAD precision.
- If Genesis cannot stably propel the four-wheel differential model after the
  focused R2 work has tested joint axes, inertia, contact/friction, gains,
  effort bounds, timestep, and initial pose, report the smallest reproducer and
  measured failure. Do not silently fall back to base motion. Changing to
  Ackermann, a hidden drive body, MJCF, or a kinematic controller requires an
  explicit decision update.
- If the independent elevation coordinate cannot keep a visually coherent
  actuator depiction, repair or simplify the depiction while retaining the
  mast joint. Do not claim closed-loop linkage or actuator-force fidelity.
- If the pinned PBD elastic material or rigid-link attachment cannot meet the
  R4 contact and compute bounds, preserve the smallest direct reproducer and
  measured particle/time/memory results before proposing FEM, MPM, a bounded
  rigid compliance approximation, or a solver/coupler change. Do not adopt a
  heavier solver merely because it is more detailed.
- Any new major simulator/control framework, weakened safety invariant, or P2
  hardware scope requires owner direction.

## Completion Checklist

- [ ] `R1` through `R6` plus the final R3 manual-control criterion are accepted
  in dependency order.
- [x] The complete robot is visually represented and reviewed, including
  collision geometry and all named articulated assemblies.
- [x] Wheel contact, not free-base mutation, produces accepted drive motion.
- [x] Genesis controllers, not endpoint assignment, produce accepted
  stabilizer and mast motion.
- [x] One coarse attached PBD elastic brush compresses and recovers within the
  particle, step-time, and memory budgets; no individual bristles are simulated.
- [x] Runtime, M5, and M7 use the accepted mechanisms and capability mode.
- [x] Focused numeric, failure, deterministic-replay, and visual criteria pass.
- [ ] The product owner accepts the local interactive chassis and mast console.
- [x] `just check` and final `just ci` pass.
- [x] No P2 physical-readiness, production-CAD, or sim-to-real claim is made.
