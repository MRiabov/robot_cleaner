# Hardware definition testing

The checks that decide whether the robot exists and moved. Unit tests live
beside the code; this file lists the integration and end-to-end checks and names
the entry point that runs each one.

Three of these checks are simulator-neutral and run today. The wheel-motion
check runs in the MuJoCo tier. The articulation, brush, and passive-mast checks
are planned and will live under `tests/mujoco/` as named below. Their entry
points are backend-neutral and run on the P0 backend. None of them is an
acceptance entry point
([hardware ADR 09](../../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)).

## Integration

### The description declares every part the mechanism needs

#### Setup

`p0_robot.urdf`, read as a file.

#### Exercise

Parse the description and walk its links and joints.

#### Verify

`tests/general/simulation/hardware_definition/test_robot_description.py`
runs the drive part today: the chassis measures `0.75 m` by `0.40 m` by
`0.15 m`; all four wheels carry inertia and a collision cylinder and sit outside
the shell; the rear pair is on a continuous joint about the axle; and the front
pair is on a vertical swivel with the wheel trailing the swivel axis by
`0.04 m`, on a `0.63 m` track that clears the chassis at every steering angle.
The wheel-motion test asserts that only the rear pair carries a drive actuator.

The mast, extension, outrigger, and camera assertions remain planned: the yaw
joint is a revolute from the chassis to `mast_yaw_base`; the boom is parented to
the trunnion; the four extension joints each travel `1.25 m` and retain `0.20 m`
overlap at full travel; the contracted reach is `1.50 m` and the full reach
`6.50 m`; both outriggers and their feet stay inside the chassis shell when
retracted; each of the four camera links exists with its declared parent and
direction, and the cleaning-head camera's parent is the top mast section, with
the housing behind the head at its bottom edge and set back from the mast's
forward edge; every camera housing and the cleaning-head camera's two support
rods carry collision geometry, and the lens is the only visual-only camera
detail; every load-bearing link has collision geometry, mass, and inertia; and
every visual-only link is listed as visual-only.

#### Fail

A named link with no geometry, a wheel with no joint, an extension section that
loses its overlap at full travel, or a controller limit that does not match its
joint limit fails. A semantic name is not a mechanism.

### The mast section and load envelope match the stepped-beam reference

#### Setup

The versioned elastic mast parameter set at contracted, intermediate, and full
extension.

#### Exercise

`uv run --locked pytest -q tests/general/simulation/hardware_definition`

#### Verify

`tests/general/simulation/hardware_definition/test_elastic_mast_contract.py` —
five nested tubes preserve the contracted and full-reach geometry, the section
properties follow from the versioned dimensions, the overlap follows the
sequential extension
([ADR 07](ADR.md#07-the-simulated-mast-spends-the-tip-section-first)), the
independent stepped-beam reference reflects extension at each pose, the named
load case combines the contact, hose, and lateral components, and an invalid or
excessive parameter set is rejected.

#### Fail

A tube section that cannot support the reference load, or a parameter set whose
contracted or full reach disagrees with the description, fails.

### The semantic extension is spent one section at a time

`tests/general/simulation/hardware_definition/test_mast_extension_sections.py`

#### Setup

The four-section telescope: `1.25 m` of travel per section and `5 m` of
semantic extension.

#### Exercise

Split `0`, `1.25`, `2.5`, `2.8`, `4.9`, and `5.0 m` into per-section targets,
and attempt `-0.01` and `5.01 m`.

#### Verify

The tip section alone takes the first `1.25 m`. At `2.8 m` the second section is
`0.30 m` out while the two outer sections are still home, and at `5.0 m` all
four are at their stop. The sections add up to the semantic value at every
sample, and the two values outside the travel raise
([ADR 07](ADR.md#07-the-simulated-mast-spends-the-tip-section-first)).

#### Fail

A split that moves the base section first fails, and so does one whose sections
no longer add up to the semantic coordinate, because the measured extension is
that sum.

### The built telescope spends the tip section first

`tests/mujoco/simulation/mujoco/test_backend.py::test_the_mast_spends_the_tip_section_before_the_section_below_it`

#### Setup

The built robot on the flat scene, both outriggers deployed, and a `1.6 m`
extension target.

#### Exercise

Send an extension target and step `320` control ticks, the point where the
ramp reaches the `1.6 m` target with the setpoint walk.

#### Verify

The measured joints are `1.25 m` on the tip section and about `0.35 m` on the
next one, while the two outer sections stay within `20 mm` of home; the semantic
extension reads about `1.6 m`, which is their sum; and the head reaches the same
height as the equal-split mechanism did, so the order changes the load path and
not the reach.

#### Fail

A backend that writes `extension / 4` to every joint puts all four sections at
`0.40 m` and fails.

### The chassis IMU measures the tilt

`tests/mujoco/simulation/mujoco/test_backend.py::test_the_chassis_imu_measures_the_chassis_tilt`

#### Setup

The built robot on the flat scene, spawned at a known pitch and roll and held
there by the chassis weld at its compiled spawn pose. Mast entry's anchor holds
the pose measured when it engages, which on flat ground is the settled, level
pose, so the case activates the compiled weld directly as a jig.

#### Exercise

Settle the machine and read the snapshot's chassis tilt.

#### Verify

The measured roll and pitch are within `0.005 rad` of the spawned attitude, and
the sample's simulation time equals the snapshot time. The accelerometer and
gyroscope are resolved by name from the chassis frame, not from the body matrix.

#### Fail

Reading the chassis rotation from the solver, or defaulting to level, would
report an attitude the machine does not measure.

### A deployed outrigger carries a load above its actuator ceiling

`tests/mujoco/simulation/mujoco/test_backend.py::test_a_deployed_outrigger_locks_under_a_support_load`

#### Setup

The built robot on the flat scene, both outriggers deployed to the support pose,
and the mast at a working elevation that loads a front leg above the outrigger's
force ceiling.

#### Exercise

Hold the pose for the settle window and read the stabilizer joint and the foot
load.

#### Verify

The deployed leg stays within `5 mm` of its applied support pose while the foot
reports a load above the actuator ceiling, the `0.24 m` deployment interlock
stays satisfied, and the runtime admits the mast actuator command. The lock
carries the load; the position actuator does not.

#### Fail

A leg held only by the position servo sinks to `0.2127 m` under about `490 N`
and trips the interlock with `MAST_PRECONDITION_FAILED`
([ADR 09](ADR.md#09-the-simulated-outrigger-locks-when-deployed)).

### Manual control stays inside the accepted articulation limits

#### Setup

The manual control key table and the articulation parameter set.

#### Exercise

`uv run --locked pytest -q tests/mujoco/simulation/mujoco/test_viewer.py`

#### Verify

`tests/mujoco/simulation/mujoco/test_viewer.py::test_key_codes_map_onto_the_manual_vocabulary`
covers the key mapping. The held-key and mode-switch behaviour is exercised by
the manual acceptance run
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`
with `--scripted`; it has no focused general-tier test yet, so every commanded
yaw, elevation, and extension target staying inside the accepted limits, a held
key producing a persistent velocity target rather than chained settles, released
keys installing a hold, opposed drive keys producing a zero target, and a mode
switch stopping the chassis and parking the mast before mobility resumes remain
unverified by a test.

#### Fail

A key that can ask for a target past a limit, or a mode switch that leaves a
wheel target live, fails.

## E2E

### Wheel contact moves the chassis

#### Setup

The robot reset on a flat collision-bearing plane with the declared initial
joint values, seed `41`, a `0.01 s` step, and the versioned wheel parameter set.

#### Exercise

The MuJoCo-tier test is the scripted measurement:

```bash
uv run --locked --extra sim pytest -q \
  tests/mujoco/simulation/hardware_definition/test_wheel_motion.py
```

The owner's interactive entry point is
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`.

#### Verify

`tests/mujoco/simulation/hardware_definition/test_wheel_motion.py`: `0.20 m/s`
for `2.0 s` travels `0.25` to `0.55 m` forward with less than `0.05 m` lateral
drift and less than `0.10 rad` heading error; reverse is within 25% of that
magnitude; `±0.30 rad/s` curves produce the matching yaw sign with at least
`1.4 rad` of heading change within `5.0 s`, and at least `0.15 m` of travel;
zero targets stop below `0.02 m/s` within `1.0 s` and travel less than `0.10 m`
further; at least three wheels keep ground contact and the chassis never
touches the ground; and a repeat of one case reproduces the final planar pose
within `1e-4 m` and `1e-4 rad`.

#### Fail

The run holds with every post-reset pose, velocity, and joint-position setter
patched to raise, so a free-base write or an assigned pose fails instead of
passing. A wheel that never reports contact, or a chassis that touches the
ground, fails.

#### Mocked

None. Only the simulator's own contact can produce this result.

### Articulation progresses over many steps

#### Setup

The robot stopped on the same plane, both outriggers deployed, the versioned
articulation parameter set, and seed `41`.

#### Exercise

`scripts/robot/evaluate_articulation_motion.py --output-dir <dir>` runs
deploy, yaw, elevate, extend, retract, and the failure cases.

#### Verify

Planned at `tests/environment_generation/test_robot_motion.py`: both outriggers
deploy over at least `0.5 s` and report bilateral ground contact; yaw,
elevation, and extension each produce at least 20 progressive non-terminal
samples, land within `0.01 rad` or `0.01 m`, stay inside their joint limits, and
settle below their residual speed; extension spends the tip section's stroke
before the next section moves; a sustained `200 N·m` moment on the elevation
axis leaves the modeled `1.047 rad` top stop within `0.05 rad`, and a `-200 N·m`
moment leaves the `0.18 rad` bottom stop within `0.05 rad`
(`test_the_lower_elevation_stop_holds_against_an_upright_moment`); roll and
pitch stay within
`5` degrees and base drift below `0.02 m`; and stop, timeout, and an
out-of-limit request each leave a finite held pose with the matching reason.

#### Fail

An axis that reaches its requested endpoint in the first step produces no
progressive samples and fails, which is what an assigned endpoint looks like.

### The brush compresses and recovers

#### Setup

The articulated head facing a fixed pane, the versioned brush parameter set, and
the `soft_contact` capability.

#### Exercise

`scripts/robot/demonstrate_robot_brush.py --seed 41 --output-dir <dir>`
approaches along the pane normal, holds, and retreats.

#### Verify

Planned at `tests/environment_generation/test_robot_brush.py`: the tuft bed
exists with its declared tuft count and each tuft on its own slide, with only
the backing layer attached; compression lands between `0.002 m` and `0.020 m`;
the rigid carrier keeps at least `0.002 m` clearance; the hold stays attached
and finite; the exposed face returns within `0.002 m` of rest within `1.0 s`;
the chassis stays inside its drift and tilt bounds; and the paired benchmark
stays inside the declared median step time and added memory budget against
`visual_only`. An actuator command that would otherwise drive the head through
the pane leaves the tuft's outer face within `1 mm` of the exterior face and the
slide inside its travel, because the tuft pair owns the contact
([ADR 10](ADR.md#10-the-brush-owns-its-contact-stiffness)). The same run reads
the deepest tuft, so an edge-loaded bed cannot report a bed average.

#### Fail

A `visual_only` run cannot satisfy this check, and a rigid or visual-only brush
that reports compression fails as a contradiction.

### The extended mast bends and recovers passively

#### Setup

The integrated robot at `0`, `2.5`, and `5.0 m` extension with the versioned
elastic mast parameter set, seed `41`, and the `2 ms` physics substep.

#### Exercise

`scripts/robot/evaluate_elastic_mast.py --output-dir <dir>` settles
under gravity, applies the named transverse load, and releases it.

#### Verify

Planned at `tests/environment_generation/test_robot_elastic_mast.py`: gravity
produces finite non-zero head deflection; the static response stays within 20%
of the overlap-aware stepped-beam reference at each extension; the named lateral
and hose load bends both transverse axes within the recorded deflection and
curvature bounds; the head recovers within `0.010 m` and `0.010 m/s` of its
gravity equilibrium; and an excessive load, a non-finite value, or a
non-recovering head raises the matching elastic fault and stops water.

#### Fail

An assigned elastic coordinate fails, because the run patches the post-reset
setters to raise. A mast that stays rigid, or a deflection that does not
recover, fails.

### A description revision gets a visual and motion review

#### Setup

One robot description and controller revision, and the canonical camera list.

#### Exercise

`scripts/robot/render_robot.py` renders the exterior, semantic,
collision, and articulation views, and the motion checks above produce their
frame sequences.

#### Verify

Planned at `tests/environment_generation/test_robot_review.py`: every named view
and pass exists with its digest, the minimum, middle, and maximum articulation
poses stay inside the joint limits, the collision review is derived only from
the description's own collision geometry, and a person or a fresh reading
confirms that the created geometry shows the assemblies, the brush depth, and
the motion. A description or controller revision change invalidates the review.

#### Fail

A review that cannot fail on a missing assembly is decoration. The review names
what it inspected and which revision it accepted, and it is re-run when the
revision changes.
