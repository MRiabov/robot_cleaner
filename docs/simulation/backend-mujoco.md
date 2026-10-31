# The MuJoCo backend

MuJoCo is the P0 simulator backend
([simulation ADR 03](ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
It owns reset, stepping, and simulation time behind the simulator-neutral
contracts in [the architecture](architecture.md), and it is where a P0 job runs.

The package does not exist yet. `src/robot_cleaner/simulation/mujoco/` is
absent, `mujoco` is not a locked dependency, and every scene still runs on the
frozen Genesis adapter. The measurement that justified the choice, and its own
limits, are in
[the CPU benchmark](experiments/2026-10-29-mujoco-cpu-benchmark.md).

## What it builds from

**The robot comes from the canonical URDF.** `p0_robot.urdf` is loaded through
`mujoco.MjSpec` and everything MuJoCo needs beyond it is added at model-build
time: a free base on the chassis, velocity actuators on the four wheels,
position actuators on mast yaw, mast elevation, the four extension joints, and
both outriggers, and the passive stiffness and damping of the elastic mast. URDF
is an import format for MuJoCo, not its native one: the parser accepts a subset
and does not schema-check it, so the URDF stays the single description of the
robot and no second, hand-maintained MJCF is written
([hardware-definition ADR 01](hardware-definition/ADR.md#01-the-robot-is-described-in-urdf)).

The benchmark's robot description built this way had 53 velocity degrees of
freedom, and 91 with the 26-segment reduced beam in place of the mast. The robot
collided with the scene and not with itself, because the overlapping telescope
sections otherwise generate contact inside the mechanism.

**The scene comes from the OpenUSD stage.** The backend imports the registered
stage, which carries the physics its objects need: `UsdPhysics` for mass,
inertia, joints, collision, and drives, and `mjcPhysics` for the settings MuJoCo
needs beyond it. `ResidentialSceneSpec` is the source the stage is generated
from, not a second physics input
([simulation ADR 07](ADR.md#07-the-stage-is-the-physics-input)). One
input means a review image and a simulation cannot disagree about geometry.

The terrain height field is the one native input: no USD schema carries a height
field, so the backend builds an `hfield` from the height map the manifest
records. Everything else physics uses is a prim in the stage.

One prim per semantic id becomes one MuJoCo entity:

| Stage content | MuJoCo representation |
| --- | --- |
| the terrain height map the stage references | a native `hfield` |
| box prims and vegetation bounds | native boxes |
| gable and hip roof prims | convex meshes, where the convex hull is exact |
| `DYNAMIC_RIGID` prims | free bodies |
| `KINEMATIC_VISUAL` prims | geoms with collision disabled |

The importer is experimental in `3.17.0`. A limitation that blocks a faithful
import — a height field, a contact, an actuator, or an articulation — switches
the backend to the specification-built path recorded as the fallback in
[simulation ADR 07](ADR.md#07-the-stage-is-the-physics-input). Nothing
writes back into the stage: it is generated once from the specification and then
read.

**The physics step is at most 2 ms.** The benchmark measured 4.5 to 15 times
real time with the brush in contact at 2, 3.3, and 5 ms steps, and the
26-segment reduced beam diverged at 3.3 ms. The 2 ms ceiling comes from that,
together with
[hardware-definition ADR 03](hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam).

## What it owns

- **Reset.** The scene is created once, reset to the admitted spawn and the
  declared initial joint, mast, and outrigger values, and then settled. A
  settled reset is part of the contract, not a convenience: the scene loading
  stage hands over a scene whose measured planar and angular speeds are inside
  the recorded bounds.
- **Stepping.** Simulation time advances only when the caller asks for steps.
  One actuator command does not step the scene by itself, and no wall-clock
  delay advances a job.
- **Simulation time.** Every `SimulationObservation` carries the step index and
  the simulation timestamp, and every fault carries the simulation time at which
  it was raised. The two-rate split is in [timing](timing.md).
- **Measurement.** Contact on each wheel and each outrigger foot, chassis pose
  and velocity, joint positions and limits, brush compression, and mast
  deflection are read from the solver and returned as measured values. The
  backend resolves its own indexes from semantic ids and never returns them.
- **Rendering, optionally.** A run may render through MuJoCo's OpenGL renderer,
  through Filament, through the offline renderer behind the render contract, or
  not at all. The choice does not change a simulated result.

## What Genesis still is

Genesis is the frozen reference. It keeps running the whole application while
the MuJoCo package is built, and it receives no new feature work and no further
optimisation. Its recorded cost is 98.7 to 220.6 s to build one representative
residential scene, 0.74 to 0.84 times real time with the visualizer disabled,
and 7.5 to 7.9 GB peak memory. On the same laptop MuJoCo compiled the same
scenes in 4.4 to 7.4 ms and stepped at 4.5 to 15 times real time with the brush
in contact, in about 129 MB.

Every mechanism and motion check it once carried is re-proven on MuJoCo; a
Genesis result is a regression reference, never acceptance. Genesis is deleted
once the motion-backed reruns, the scene loading stage, and the policy
observation binding pass on MuJoCo. The steps that remain are in
[the ledger](../todo/README.md).

## Migration order

The order is capability work, because each step produces a working result rather
than scaffolding for the next.

1. **The package and its import rule.** Add the locked dependency, the backend
   package with a URDF robot builder and a `ResidentialSceneSpec` scene builder,
   an import-boundary check that refuses a MuJoCo import outside the package,
   and one end-to-end test that starts the backend, resets, steps, and reads a
   measured value. Nothing else moves until this exists.
2. **The robot mechanism, re-proven.** The created geometry and motion review
   (`ROB-005`), wheel-driven travel (`ROB-003`, `MOB-017`), mast and outrigger
   articulation (`ROB-004`, `ARM-012`), passive mast compliance against the
   `0.1127 m` analytic reference (`ARM-013`), and the compliant brush
   (`ROB-006`). The brush measurement decides between a tuft array and a flex
   body.
3. **The motion-backed reruns.** Autonomous pane cleaning (`CLN-005`) and job
   site navigation (`MOB-008`) rerun on MuJoCo, with earlier results kept as
   history.
4. **The scene loading stage and the policy observation binding** rerun on
   MuJoCo, so a generated scene again produces measured observations end to end.
5. **The CI tier rules.** The test tiers, lifecycle budget, SDF resolution
   budgets, terrain proxy, and culling rules of the Genesis tier are replaced by
   MuJoCo-tier rules. None of that machinery is ported without a measured need,
   because it existed to make a scene build that now takes milliseconds
   affordable.
6. **Genesis removal.** Delete the adapter, its tests, its dependency, and the
   scripts that only serve it.
