# 0018: Replace Genesis With MuJoCo As The P0 Simulation Backend

Status: Accepted
Date: 2026-10-29
Owner: Maksym Riabov
Related requirements: `ROB-001` through `ROB-006`, `MOB-017`, `ARM-012`, `ARM-013`, `ENV-009`
Related architecture: [Simulation architecture](../software/simulation/architecture.md), [MVP software stack](../software/stack.md), [implementation plan](../software/implementation-plan.md)
Related evidence: [MuJoCo CPU benchmark](../development/mujoco-cpu-benchmark.md)
Related pull requests: this decision's documentation PR (`docs-mujoco-migration`)

## Context

Genesis was selected as the P0 simulator and execution environment. Its design
targets thousands of identical environments batched on a GPU. P0's workload is
the opposite: at most about four concurrent environments, each one large,
heterogeneous residential scene with one complex articulated robot. The
developer laptop has no discrete GPU, and CI and Salad workers are CPU hosts.

Recorded repository evidence on that workload shows simulator cost dominating
development:

- **Scene build:** `Scene.build` took 98.7-220.6 s, and reset took up to 53 s.
- **Stepping:** the bare `Scene.step()` reached only 0.837x real time on the
  developer laptop. The user reports that stepping stayed below real time even
  on an idle RTX 4090.
- **Memory:** peak RSS was about 7.8 GB per process.
- **Cost of the brush:** the PBD brush costs about 13.6x a visual-only step.
- **Engineering effort:** a large share of the repository exists only to make
  Genesis affordable:
  - the one-init/one-scene/one-build test atlas and its lifecycle gates;
  - SDF resolution budgets;
  - terrain and content culling;
  - two-rate safety sampling forced by device/host transfer cost;
  - the CI terrain proxy.

The [MuJoCo CPU benchmark](../development/mujoco-cpu-benchmark.md) loaded the
canonical robot URDF and real generated scenes on the same laptop, building
each scene directly from the simulator-neutral `ResidentialSceneSpec`:

- **Compile:** 4.4-7.4 ms per complete scene.
- **Stepping:** 4.5-15x real time with the brush in contact with a real pane.
- **Memory:** about 129 MB peak RSS.
- **Parallelism:** four parallel processes ran without measurable slowdown.
- **Determinism:** final states were bit-identical across repeated and parallel
  runs.

The residential scene model is nearly all oriented boxes plus exactly convex
prisms, so no convex decomposition is needed.

## Decision Drivers

- Make a full residential scene build and step fast enough for a developer to
  iterate, on CPU, without per-scene minutes.
- Run at least four concurrent environments on commodity CPU hosts.
- Preserve deterministic, fixed-seed replay.
- Preserve the existing simulator-neutral boundary: policy and runtime code
  never import simulator APIs.
- Represent the articulated robot, wheel-ground contact, the elastic mast, and a
  compliant brush with the fidelity that P0 claims, and no more.
- Remove Genesis-specific engineering rather than port it.

## Considered Options

### Option 1: Keep Genesis and continue optimizing

Possible further work includes native `gs.morphs.Terrain` for collidable
terrain instead of triangle meshes, more culling, and GPU workers.

- **Against:** the bare-step ceiling is below real time on the actual scene, so
  even with zero application overhead the scene cannot run in real time on the
  laptop.
- **Against:** a GPU tier does not fit P0's environment count or budget.
- **For:** existing M3-R1 evidence would be kept.
- **Against:** the repository keeps paying the atlas, budget, and culling tax.

### Option 2: MuJoCo, serial CPU simulation

A mature rigid-body simulator with soft-constraint contact, native heightfields,
passive joint stiffness and damping, tendons, equality constraints, flex bodies,
and an optional GPU path (MJX or MuJoCo-Warp).

- **For:** it loads URDF through `MjSpec`, so the canonical description is
  unchanged.
- **For:** model compile takes milliseconds, and memory is small.
- **Against:** collision is convex-only, so concave meshes need decomposition or
  primitives. The scene model already uses boxes and convex prisms.
- **Against:** its native renderer is basic OpenGL.
- **Against:** contact parameters need deliberate per-part tuning (see
  Consequences).

### Option 3: Isaac Sim / Isaac Lab (PhysX)

- **For:** photoreal RTX sensors and native OpenUSD.
- **Against:** it needs an NVIDIA GPU, has minute-scale startup and stage
  loading, and is a heavy install.
- **Against:** it does not solve the build-time problem, and it ties P0 to GPU
  hosts.

### Option 4: Drake

- **For:** best-in-class hydroelastic compliant contact.
- **Against:** it is slower and has a steeper modeling and tooling cost than
  P0's fidelity claims need.

### Option 5: PyBullet

- **For:** fast startup on CPU.
- **Against:** weaker contact quality and little active maintenance.

## Decision

Adopt **MuJoCo** (pinned `mujoco==3.17.0` when the dependency is added) as the
P0 physics and in-loop simulation backend, replacing Genesis.

### Robot description

- `p0_robot.urdf` remains the single canonical hand-maintained robot
  description.
- MuJoCo loads it through `MjSpec` and adds, at model-build time: the free base,
  actuators, passive joint stiffness and damping, brush tufts, and collision
  filtering.
- No hand-maintained MJCF is introduced. This keeps Decision 0001's URDF
  choice; its Genesis-specific clauses move to the MuJoCo adapter.

### Scene construction

- The physics scene is built directly from the simulator-neutral
  `ResidentialSceneSpec`, not from the OpenUSD stage:
  - the neutral height field becomes a native `hfield`;
  - boxes become native boxes;
  - gable prisms and hip roofs become convex meshes;
  - vegetation collides through its declared conservative bounds;
  - `DYNAMIC_RIGID` objects become free bodies;
  - `KINEMATIC_VISUAL` objects never collide.
- OpenUSD remains a one-way delivery format to offline renderers
  ([Decision 0016](0016-blender-offline-rendering-authority.md)).

**Drive model.** The four-wheel differential/skid-steer abstraction of
[Decision 0006](0006-genesis-p0-robot-model-and-drive.md) is retained.

**Elastic mast.** The reduced rigid-beam representation of
[Decision 0009](0009-genesis-elastic-mast-representation.md) is retained,
expressed as MuJoCo passive hinge stiffness `EI/h` and damping. The 26-segment
beam requires a physics step of at most 2 ms; the control loop stays at 100 Hz.

**Brush.** Decision 0006's coarse PBD volume is superseded by a compliant tuft
array: sprung, damped, travel-limited slide-joint tufts with an explicit contact
stiffness. A MuJoCo flex body remains the measured alternative if tuft
granularity proves insufficient.

**Camera rendering.** The in-loop camera renderer is a configurable backend,
selected per run in configuration and never inferred from the environment:

- `none`: no camera images (physics-only runs);
- MuJoCo native OpenGL;
- MuJoCo Filament;
- Blender (Eevee) on a remote GPU worker.

The benchmark measured windowless Filament with PBR textures at about 20 ms
per 640×480 frame on the laptop's integrated GPU. A 25 fps camera kept the
simulation faster than real time, so a realistic in-loop camera does not need a
remote GPU.

Every backend renders the same MuJoCo state at the same simulation time, and
the simulation waits for frames, so the backend changes wall time and image
realism but never simulated behaviour. Each run records the backend and its
revision with its other parameters. Physics never depends on the renderer.

Remote rendering latency of a few hundred milliseconds per frame is acceptable:
robot perception and training pipelines already tolerate that latency, and the
simulation waits rather than dropping frames.

Recorded runs store enough per-frame state (simulation time, `qpos`, and camera
poses) to re-render them with a different backend. For example, human
demonstrations can be collected live with a MuJoCo renderer and then re-rendered
offline in Blender for training data.

**Ownership of simulation time.** MuJoCo owns reset, stepping, and simulation
time. It implements the same simulator-neutral environment contracts. Policy and
runtime code must not import `mujoco`, just as they must not import `genesis`.

**Genesis.** Genesis is frozen: no new Genesis feature work. It remains runnable
as a reference only until the MuJoCo migration reaches M5/M7 rerun parity. Then
the Genesis adapter, its CI tier, its lifecycle rules, and its dependencies are
removed.

**Supersession.**

- Decisions 0001, 0006, and 0009 are partially superseded:
  - their simulator-specific mechanisms move to MuJoCo;
  - their model choices stand.
- Decision 0016 keeps its proposed status. Its "parity with Genesis" floor
  becomes parity with the neutral scene identity.

## Consequences

### Positive

- Scene build drops from minutes to milliseconds, and stepping becomes several
  times faster than real time on CPU. Developer iteration, CI, and multi-env
  evaluation fit commodity CPU hosts.
- Peak memory falls from about 7.8 GB to the low hundreds of MB, so four
  environments fit on the laptop.
- Genesis-specific machinery becomes unnecessary and can be deleted:
  - the atlas lifecycle;
  - SDF budgets;
  - the terrain CI proxy;
  - collision-content culling;
  - device/host transfer cadence workarounds.
- Repeated and parallel runs give bit-identical final states.

### Negative Or Cost

- Genesis-produced acceptance evidence does not transfer: M3-R1 (R1-R5), the
  suspended M5/M7 motion-backed reruns, and M9 LOAD/OBS binding. Each gate must
  be re-expressed simulator-neutrally where it names Genesis mechanisms, then
  re-proven on MuJoCo.
- Contact needs deliberate tuning:
  - MuJoCo's default soft contact is scaled by mass. On 5 g tufts it behaves
    like a roughly 12 N/m spring, so the brush sinks into the glass instead of
    compressing. Brush and other light contacting parts need an explicit
    `solref` stiffness.
  - Elastic-mast compliance transfer is untuned. A 25 mm commanded press gave
    only about 1 mm of compression on the 5-stage URDF mast.
- The in-loop camera observation renderer must be re-provided. It becomes a
  configurable backend rather than a single choice (see Decision).
- The roughly 25k-line Genesis adapter is ported, not reused. The benchmark
  showed that scene generation, OpenUSD, and contracts (about 30k lines)
  transfer unchanged.

### Follow-Up Work

Each step is a separate PR:

1. **MJ-0 (this PR).** This decision, the benchmark evidence, and the canonical
   documentation updates.
2. **MJ-1.**
   - Add the locked `mujoco` dependency.
   - Add `src/robot_cleaner/simulation/mujoco/`: a URDF robot builder and a
     neutral-scene builder implementing the existing environment protocols.
   - Add an import-boundary static check.
   - Add a `tests/mujoco/` tier with at least one end-to-end test.
3. **MJ-2.** Re-prove the M3-R1 mechanism gates on MuJoCo:
   - model review;
   - wheels (R2);
   - mast articulations (R3);
   - elastic mast against the existing `0.1127 m` analytic oracle (R3E);
   - compliant brush (R4, re-expressed for the tuft array);
   - runtime binding (R5).
4. **MJ-3.** Rerun the motion-backed M5 and M7 acceptance, then M9 LOAD/OBS
   binding.
5. **MJ-4.** Replace the Genesis CI tier and its `AGENTS.md` lifecycle and
   performance rules with MuJoCo tier rules.
6. **MJ-5.** Delete the Genesis adapter, its tests and dependencies, and
   Genesis-only scripts. Mark Genesis-specific task documents superseded.

Open choices to settle before the steps that need them:

- Default camera backend per workflow (before MJ-3): settled by measured
  per-frame time and side-by-side image review of the configurable backends.
- Tuft array or flex brush (MJ-2): settled by R4 evidence.
- Whether torch remains a core dependency once Genesis no longer pulls it in.
  Settled by the dependency split: torch and huggingface-hub are in the `ml`
  extra and are not base dependencies.

## Validation And Revisit Trigger

The decision is validated when MJ-2 re-proves the M3-R1 mechanism gates on
MuJoCo and MJ-3's M5/M7 reruns pass, while a complete residential runtime scene
both builds and steps the repository's real runtime loop faster than real time
on the developer laptop.

Revisit if any of the following happens:

- the compliant-brush or elastic-mast gates cannot reach their existing
  fidelity bounds in MuJoCo (for example, mast deflection within 12% of the
  analytic reference);
- the full runtime loop on a residential scene falls below 2x real time on the
  laptop;
- P0 scope grows to require GPU-batched environment counts or photoreal
  in-simulator sensing that MuJoCo cannot supply.
