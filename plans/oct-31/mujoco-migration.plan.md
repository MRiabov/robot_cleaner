# MuJoCo migration plan

Status (2026-11-01): **MJ-0 through MJ-1a implemented; MJ-1b partial.** The
package, its tier, the interactive drive entry point, the wheel/travel checks,
the whole-window planner, and a cleaning executor exist. There is no accepted
mechanism, cleaning, or navigation verdict yet. The measurements, the faults
found, and what remains are in
[the implementation report](mujoco-implementation-report.md). The plan was
written when this file was the only MuJoCo artifact; the original trigger text
is kept below for that record. The trigger to start is code-restructure PR 13
([code restructure](../oct-29/code-restructure.plan.md#pr-13---add-pyrefly-and-enforce-it-as-the-last-check)):
PRs 11-12 rename symbols and serialized names first, so the backend is written
once, in its final paths and final names. Until then this file is a reviewed
shape, not a queue.

Ephemeral by [the plan convention](../README.md). The durable outcome moves into
`docs/` before this file is deleted.

Context and decisions:

- [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) -
  MuJoCo owns reset, stepping, and simulation time behind the simulator-neutral
  contracts; the dependency is pinned at `3.17.0`.
- [simulation ADR 07](../../docs/simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render) -
  physics is built from `ResidentialSceneSpec`; the OpenUSD stage is its render,
  and the two derivations are compared by a bounds check per semantic id.
- [simulation ADR 08](../../docs/simulation/ADR.md#08-one-entry-point-validates-and-builds) -
  one call validates and builds; there is no separate admission stage and no
  factory protocol that a job does not pass through.
- [simulation ADR 09](../../docs/simulation/ADR.md#09-the-control-tick-is-fixed-and-physics-substeps-under-it) -
  the control tick is fixed at `0.01 s`; physics substeps under it at no more
  than `2 ms`, so MuJoCo takes five.
- [simulation ADR 10](../../docs/simulation/ADR.md#10-a-scene-is-three-files-and-the-openusd-stage-is-self-contained) -
  a scene is a manifest, a self-contained OpenUSD stage, and a sidecar; the
  asset-store lock manifest is the asset authority.
- [hardware ADR 09](../../docs/hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend) -
  the robot's mechanism proof comes from the P0 backend; Genesis is never a
  mechanism acceptance backend.
- [hardware-definition ADR 03](../../docs/simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam) -
  the mast bends through passive reduced-beam hinges with `EI/h` stiffness and
  `2ζ√(k·J)` damping; the stepped Euler-Bernoulli beam is the static reference.
- [terrain ADR 03](../../docs/simulation/scene/features/terrain/ADR.md#03-the-scene-declares-which-objects-are-regions-of-the-height-map) -
  the scene object declares its terrain-region membership; no exporter constant
  decides it.
- [The MuJoCo backend](../../docs/simulation/backend-mujoco.md) - the
  specification of what the backend builds, owns, and replaces, and the
  six-step migration order this plan turns into PRs.
- [The CPU benchmark](../../docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md) -
  the measurement that justified the choice, including its own failures and
  limits.
- [The July 2026 abandoned-PR triage](../oct-29/abandoned-pr-triage-2026-07.md) -
  the cleaning pass was closed unmerged; only its simulator-neutral policy lines
  are ported, and no earlier cleaning or navigation result is acceptance.
- [The code critique](review/code/code-audit.md) - the software seams that must
  be repaired before the backend is built: the two backend ports, the validation
  handoff, the load identity, the neutral loop, terrain membership, the fake
  scenarios, and the qualification corpus.

The plan implements those decisions. It does not reopen the backend choice, the
OpenUSD decision, renderer freedom, the URDF as the single robot description,
the fixed control tick, or the rule that Genesis produces no mechanism
acceptance evidence.

## Where the migration sits

The build order says step 6, "The articulated robot and its motion", is verified
by "the drive script and the owner watching"
([the build order](../../docs/development-plan.md#the-build-order)). The same
repository decides that the drive script is MuJoCo-only. The consequence is not
yet written into the build order and this plan must not hide it:

- **M3 closes behind MJ-0 and MJ-1.** The robot cannot be shown moving on
  Genesis as acceptance evidence, so the mechanism milestone waits for the
  package and the mechanism work.
- **M5 and M7 get their first motion-backed acceptance behind MJ-2.** No
  motion-backed cleaning or navigation acceptance has passed. The July 2026
  cleaning pass (`#232`, `#233`) was closed unmerged on the replaced robot, and
  the in-repo scenario and navigation checks exercise a fake environment. MJ-2
  is the first acceptance, not a rerun; the July work is a source of
  simulator-neutral code, not an earlier result.
- **M3, M5, and M7 close on manual acceptance, not on a test tier.** The owner
  runs the feature's `verification.md` case, sees the recording, and records a
  verdict. A green MuJoCo test is evidence for that review, not the acceptance.
- **The manual surface for the machine is a keyboard drive loop.** Steps 4 and 6
  are accepted by the owner driving the MuJoCo robot through the runtime with
  the existing key contract, not by watching a scripted trace. The Genesis
  `drive_genesis_robot.py` is the reference; its backend-neutral replacement
  lands in MJ-1a and is extended in MJ-1b. Cleaning and navigation are
  autonomous, so their acceptance is the recorded pass or route; the keyboard
  loop is how the owner positions or takes over, not how an autonomous pass is
  proved.
- **The slide is a documentation change, not a renumbering.** A note on step 6
  and on the M3/M5/M7 acceptance sentences is enough; renumbering the build
  order would invalidate every reference and would not change the order of
  work.

[The MuJoCo backend](../../docs/simulation/backend-mujoco.md) says the
"motion-backed cleaning and navigation reruns were measured on Genesis and are
re-proven on MuJoCo". That sentence is not supported. The cleaning pass was
closed unmerged, its coverage was runtime-reported, and the navigation evidence
is a demo path; [the development context](../../docs/development-context.md)
already says no motion-backed acceptance has passed for either. Correcting that
sentence, and the "rerun" wording in
[the simulation todo](../../docs/simulation/todo.md), is part of the docs slide,
not a new decision.

The thesis path is the scheduling constraint, not the technical one.
[The thesis plan](review/thesis/thesis-plan.md) keeps the frozen Genesis backend
for the thesis runs and treats the migration as future work. That
is a legitimate shape: the migration may finish its technical gate at MJ-4 and
leave Genesis runnable until the thesis no longer needs it. MJ-5 is the only PR
whose date the thesis controls.

## Scope

In scope:

- The MuJoCo backend package, its robot and scene builders, its semantic
  binding, and its implementation of the existing simulator-neutral contracts.
- The mechanism re-proof, the first motion-backed cleaning and navigation
  acceptance, the scene loading stage, and the policy observation binding on
  MuJoCo.
- The `tests/mujoco/` tier, its CI job, and its measured budgets.
- Deleting Genesis once the technical gate passes.
- The canonical documents that become false when each part lands.

Out of scope:

- The scene generator, the content grammar, and the OpenUSD exporter. They are
  backend-neutral and stay as they are, except for the terrain-membership field
  that MJ-0 consumes and the bounds check MJ-3a adds.
- Policy and runtime decisions, the policy qualification suite, and the
  simulation loop's entry point. The migration re-binds existing contracts; it
  does not design a second policy or a second loop. The interactive drive entry
  point is in scope as a verification surface; it does not change the runtime's
  authorization rules.
- A mechanism redesign. The 26-segment reduced beam is the accepted
  representation; MJ-1b implements it, it does not reopen it.
- A rendering rewrite. MuJoCo's OpenGL renderer, Filament, the offline renderer,
  and "no render" remain optional behind the render contract.
- Porting the Genesis-era CI machinery - lifecycle budgets, SDF resolution
  budgets, terrain proxies, and culling rules - without a measured need. That
  machinery existed to make a scene build that now takes milliseconds
  affordable.
- Any physical claim. The benchmark is a CPU measurement, not a claim about the
  machine on a window.

## Architecture in one page

### The package

```text
src/robot_cleaner/simulation/mujoco/
  __init__.py
  backend.py        the EnvironmentAdapter: build, reset, observe, step,
                    execute_drive, execute_mast, execute_water, halt_motion, close
  robot.py          p0_robot.urdf through MjSpec: free base, actuators, passive
                    beam, collision filtering, measured frames
  scene.py          ResidentialSceneSpec to hfield, boxes, convex meshes, free
                    bodies, and collision-disabled geoms; one entity per semantic id
  binding.py        semantic id to model index, resolved once; indexes never leave
  models.py         revisions, budgets, and measured result models
```

`robot.py` may become a `robot/` package (`urdf.py`, `actuators.py`, `mast.py`,
`brush.py`) if it passes the 800-line module limit. The import-boundary check
already names `mujoco` and maps it to `simulation/mujoco/`
(`scripts/development/checks/folder_structure/check_import_boundaries.py`), so
the package is the only place a `mujoco` import may appear. No module outside it
imports Genesis either.

### The robot

`p0_robot.urdf` is loaded through `mujoco.MjSpec`. Everything MuJoCo needs
beyond the URDF is added at model-build time: a free base on the chassis,
velocity actuators on the rear pair, passive vertical swivels and rounded tread
contacts on the front pair, position actuators on mast yaw, elevation, the four
extension joints, and both outriggers; and the passive stiffness and damping of
the elastic mast. The mast is the 26-segment reduced
beam of
[hardware-definition ADR 03](../../docs/simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam),
generated from the canonical mast dimensions at build time; it is not a second
hand-maintained description and no MJCF is checked in. The five-section URDF
mast remains a benchmark comparison, not the accepted compliance representation.

The robot collides with the scene and not with itself. Overlapping telescope
sections would otherwise generate contact inside the mechanism, so the telescope
pair and the adjacent mast segments are filtered. Visual-only geometry adds no
collision and no support result. The wheel, mast, outrigger, and brush parameter
sets are the versioned ones; a second tuning of the same mechanism is refused.

### The scene

One `SceneObject` becomes one MuJoCo entity, keyed by semantic id:

| Neutral geometry | MuJoCo representation |
| --- | --- |
| the scene's one terrain height map | a native `hfield` |
| `BoxGeometry` and vegetation bounds | native boxes |
| gable and hip prisms | convex meshes, where the hull is exact |
| `DYNAMIC_RIGID` clutter | free bodies |
| `KINEMATIC_VISUAL` scene objects | geoms with collision disabled |

A scene object that declares terrain-region membership becomes a region of the
one height field, not a slab above it. This is the difference between the
benchmark's scene and the production scene: the benchmark mapped every object to
a body, so `terrain.front-gate-path` became a `0.10 m` box, `site.footpath` kept
a `0.05 m` void beneath it, and the seed-811 drive stopped at `0.76 m` with the
wheels still down. MJ-0 must not port that failure.

Prepared O7 and O8 assets are attached to the entity their semantic id names,
from the prepared asset store, so the runtime scene and the review render do not
diverge by asset set. MJ-3a adds the per-semantic-id bounds comparison between
the specification and the OpenUSD stage that
[simulation ADR 07](../../docs/simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)
requires.

### The backend

The adapter implements `EnvironmentAdapter` from
`src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py` and
exchanges `SimulationObservation`, `SimulationFault`, and the actuator command
and result contracts, and nothing else. It owns:

- **Reset.** The model is compiled once per scene, reset to the validated spawn
  and the declared initial joint, mast, and outrigger values, and settled. A
  settled reset is part of the contract, not a convenience.
- **Stepping.** Time advances only when the caller asks for steps. One actuator
  command does not step the scene, and no wall-clock delay advances a job.
- **Simulation time.** Every observation carries the step index and the
  simulation timestamp; every fault carries the simulation time at which it was
  raised.
- **Measurement.** Wheel and outrigger contact, chassis pose and velocity, joint
  positions and limits, brush compression, and mast deflection are read from the
  solver and returned as measured values, named by semantic id. The backend
  resolves its own indexes and never returns them.

### Timing and determinism

The control tick is `0.01 s`; physics substeps are `2 ms`, five per tick. The
benchmark measured `4.5` to `15` times real time at `2`, `3.3`, and `5 ms` with
the brush in contact, and the 26-segment beam diverged at `3.3 ms`, so `2 ms` is
the ceiling and not a tuning knob. The integrator is `implicitfast`, friction
cones are elliptic, and one thread per process is the measured configuration.
Repeated runs and four concurrent processes produced identical final-pose
hashes; the tier keeps a repeat test so a nondeterministic build fails loudly.

### Rendering

A run may render through MuJoCo's OpenGL renderer, through Filament, through the
offline renderer behind the render contract, or not at all. The choice does not
change a simulated result. Physics tests do not render; rendering review is an
owner-run entry point and never a CI gate.

### Testing and measurement

A new tier needs an owning document, a CI job, and explicit worker, timeout,
lifecycle, and generated-output budgets before it is added
(`tests/README.md`). MJ-0 adds the tier with those budgets, `tests/mujoco/`
mirroring `src/robot_cleaner/` below the tier, and a CI matrix row that installs
the `mujoco` extra. It does not add the tier as a performance claim; the budget
is provisional until MJ-4 measures it on the CI runner.

Every PR that changes scene build, entity creation, solver participation, or a
step-time budget reports its measurement with the change: compile time, step
time, degree-of-freedom and entity counts, and peak memory, on a named machine
and named revisions. A number without its configuration is not a measurement.

### Manual acceptance is the closing gate

A green test closes the measurable envelope; it does not accept the behaviour.
The runtime, mechanism, cleaning, and navigation steps close only when the owner
has run the feature's `verification.md` cases, seen the recording, and recorded
a verdict: accepted, or a correction that names the case
([visual acceptance](../../docs/general-architecture/verification.md#visual-acceptance)).

The runtime and mechanism cases are **interactive**: the owner holds the keys
and the robot moves through the runtime and actuator command path. A scripted
trace that replays the same targets is supporting evidence, not the manual
acceptance. The cleaning and navigation cases are **recorded autonomous runs**:
the owner starts the episode and reviews the recording, and uses the keyboard
only to position or take over. A scripted case that bypasses the runtime would
not reach the approval or refusal path the cases are about.

Each of those PRs therefore updates the owning `verification.md`:

| Feature | File | What the PR updates |
| --- | --- | --- |
| command authorization | `docs/runtime/features/command-authorization/verification.md` | the interactive drive entry point; the approval and refusal cases reached by driving; the output directory and verdict location |
| hardware definition | `docs/simulation/hardware-definition/verification.md` | the wheel, stopping, articulation, brush, and passive-mast cases; the entry point and its seed/parameters; the output directory; the verdict location |
| cleaning | `docs/policy/features/cleaning/verification.md` | the rectangular-pane case; the `Verdict` section stops saying "no entry point"; the output and verdict location |
| navigation | `docs/policy/features/navigation/verification.md` | the two-window route case; the `Verdict` section stops saying "no entry point"; the output and verdict location |

The cases are the ones already in those files. The interactive runtime set is
the command-authorization cases, reached by driving rather than by a fixture.
The hardware set is "Wheel-driven travel", "Stopping", "Articulation", "Brush
contact", "Passive mast bending", and "The failure that matters: motion that is
not caused by the mechanism". Cleaning starts with "A rectangular pane completes
inside its bounds" and keeps its refusal and interruption cases. Navigation
starts with "Two reachable windows are visited and the job ends inside" and
keeps its no-go, stale, stop-buffer, frame, and fault cases.

The entry point is a script under `scripts/manual-verification/<epic>/.../<feature>/`
(the path conflict with hardware ADR 09 is Open question 1), and it writes to
`artifacts/verification/<epic>/.../<feature>/<name>/`. The output is the case
table with its parameters and expected observable, the recording or frame set,
and the owner's verdict beside it. Git ignores the output.

A PR may merge with the test green while the verdict is still pending, but the
capability stays open and the plan's step does not close. The PR must say which
case is waiting for the owner. A test, a diagram, a projected bound, or a render
that is not a camera render of the created geometry approves nothing
([general ADR 04](../../docs/general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail)).

## Before MJ-0

These are real blocks, not notes.

| Precondition | Owner | Why it blocks |
| --- | --- | --- |
| Code-restructure PR 13 lands | code restructure | PRs 11-12 rename symbols and serialized names; the backend is written once, in final paths and final names. |
| Terrain membership is in the scene description | scene epic, terrain feature | MJ-0's scene builder reads the declaration, not the exporter frozensets. Without it the migration ports the benchmark's `0.10` to `0.15 m` lips and the `0.76 m` drive stop. |
| The docs slide is written | this plan, docs-only PR | The build order must not read step 6 as a Genesis acceptance while hardware ADR 09 says it is not, and the backend and todo documents must stop calling cleaning and navigation "reruns". |
| `p0_robot.urdf` stays canonical | hardware definition | Already true. The migration adds MuJoCo settings at build time; it does not add a second description. |
| The CI runner can install `mujoco==3.17.0` | infrastructure | The physics tier needs no GPU and no display. Rendering stays out of the gate. |

PR 13 and terrain membership must both land before MJ-0. The docs slide can land
alone, and terrain membership can land in parallel with it; MJ-0 starts only
when all three are merged.

## MJ-0 - The package and one end-to-end test

Goal: a generated residential scene and the canonical URDF robot start, reset,
step, and return a measured observation through the existing neutral contract.

In scope:

- Add `mujoco==3.17.0` to a new `mujoco` extra. The `sim` extra keeps
  `genesis-world==1.2.2` until MJ-5, because Genesis is still the runnable
  reference. The separate extra keeps each tier's install honest instead of
  installing both simulators into every sim job. At MJ-5, `sim` becomes
  `mujoco==3.17.0` and the temporary `mujoco` extra is removed, so every
  documented `--extra sim` invocation keeps working.
- Update
  `scripts/development/checks/folder_structure/check_dependency_extras.py`: add
  `mujoco` to `EXTRAS` and `HEAVY_DEPENDENCIES`, and give the new extra
  ownership of `mujoco`. The check currently allows only `ml`, `render`, and
  `sim`, and would refuse the extra before the package could be installed.
- Add `src/robot_cleaner/simulation/mujoco/` with `backend.py`, `robot.py`,
  `scene.py`, `binding.py`, and `models.py`. The robot builder includes the free
  base, the wheel and mast and outrigger actuators, the passive beam, and the
  collision filtering; the compliant brush is MJ-1c. The scene builder includes
  the terrain, boxes, prism hulls, free bodies, and visual-only geoms, and reads
  terrain membership from the specification.
- Extract the benchmark's builder logic into the package instead of copying it.
  `scripts/benchmarks/mujoco/residential_scene.py` becomes a harness over the
  package, or is deleted; there is one scene mapping, not two. The benchmark's
  old mapping is not a prototype to preserve.
- Add `tests/mujoco/` with `conftest.py`, a CI matrix row that installs the
  `mujoco` extra, and the owning-document and budget entries the tier rule
  requires. The tier is one worker by default; the benchmark's parallel result
  is verified separately, not by making every test four processes.
- Add the import-boundary test: `import mujoco` outside
  `simulation/mujoco/` fails, and `simulation/mujoco/` imports no Genesis
  module. The existing checker already names both packages; the test makes the
  rule fail in the tier that owns it.
- Add the end-to-end test at `tests/mujoco/simulation/mujoco/test_backend.py`:
  build a generated scene at a fixed seed, reset, step through the `0.01 s`
  tick, and read a measured value. Assert finite values, monotonic step index
  and simulation time, one semantic id per entity, and a repeated reset-and-step
  that reproduces the final pose.
- Add a test that the package contains no MJCF or `.xml` robot description and
  that `p0_robot.urdf` is the only robot source.

Out of scope:

- Mechanism acceptance, the factory path, the loading stage, the observation
  binding, and Genesis deletion.
- Rendering in the tier.

Acceptance:

- `uv run --locked --extra mujoco pytest -q tests/mujoco` passes.
- `uv run --locked pre-commit run --all-files` passes, including the import
  boundary and the file-size checks.
- The end-to-end test starts, resets, steps, and reads a measured value; it does
  not assert a mechanism claim.
- The PR records compile time, step time, entity and degree-of-freedom counts,
  and peak memory for the seed it uses.

## MJ-1a - Wheel-driven travel and stopping

Goal: accepted drive commands move the chassis through wheel-ground contact and
stop inside the recorded envelope.

In scope:

- `execute_drive` through rear-pair velocity actuators; the front pair is a
  passive caster and carries no drive actuator. No direct base velocity writes
  and no pose setters. The versioned wheel parameter set supplies the radius,
  gearing, limits, contact properties, and the target ramp.
- Add the backend-neutral interactive drive entry point
  `scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`
  (path per Open question 1) with the existing `DriveTarget` keys: `w`, `a`,
  `s`, `d`, stop, and quit. It drives the MuJoCo session through
  `RuntimeController` and the actuator command path, exactly as the Genesis
  `drive_genesis_robot.py` does. This is the owner's manual acceptance surface
  for wheel travel and stopping, not a test harness. It writes the
  `capture_keyboard_evidence.py` output shape: a frame set or recording and a
  one-screen summary of the held keys, the targets, and the measured response.
- Port
  `tests/general/runtime/features/control_loop/test_drive_genesis_robot.py` to
  `test_drive_robot.py`; the key-to-target mapping, held-key behaviour, opposed
  keys, release-to-hold, and mode switch stay simulator-neutral.
- The MuJoCo-tier wheel-motion test runs forward, reverse, left curve, right
  curve, and stop at the seed and parameters of the case table. It is the
  scripted measurement that supports the interactive case; it does not replace
  it.
- `tests/mujoco/simulation/hardware_definition/test_wheel_motion.py` asserts the
  [requirements](../../docs/simulation/hardware-definition/requirements.md)
  bounds: `0.20 m/s` for `2.0 s` travels `0.25` to `0.55 m`, lateral drift below
  `0.05 m`, heading error below `0.10 rad`, at least three wheels in contact, no
  chassis contact; reverse within 25 %; the two curves produce the matching yaw
  sign, at least `1.4 rad` of heading change, and at least `0.15 m` of travel;
  zero targets stop below `0.02 m/s` within `1.0 s` and travel less than
  `0.10 m` further; a repeat reproduces the final planar pose within `1e-4 m`
  and `1e-4 rad`.
- Re-run the seed-811 drive on the production scene builder after the terrain
  membership lands, and record the travel. The benchmark's `0.76 m` stop was a
  scene-geometry limit, not a driving result; it must not be cited as one.

Out of scope:

- Curved-path planning, navigation, and the policy. This is the mechanism
  envelope, not a route.

Acceptance:

- The test passes at the recorded seed and parameters.
- The owner drives the robot with the keyboard through the runtime: forward,
  reverse, both curves, and stop. The key release installs a hold, opposed keys
  produce zero, and a mode switch parks the chassis. This is the manual
  acceptance; the scripted wheel-motion run is the supporting measurement.
- [Hardware-definition verification](../../docs/simulation/hardware-definition/verification.md)
  and
  [command-authorization verification](../../docs/runtime/features/command-authorization/verification.md)
  name the interactive entry point, its seed and parameters, and the output
  directory for the wheel-driven travel and stopping cases. The owner records a
  verdict; a green test only closes the envelope.
- The PR records the travel per case and the step time at `2 ms`.

## MJ-1b - Mast, outriggers, and passive compliance

Goal: yaw, elevation, extension, and both outriggers progress over many
simulator steps under bounded control, and the mast bends passively to the
stepped-beam reference and recovers.

In scope:

- Position actuators on yaw, elevation, the four extensions, and both
  outriggers; joint limits from the description; a held target rather than
  chained settles.
- The 26-segment reduced beam: nominal `0.25 m` collision-bearing segments, two
  orthogonal hinges each (`6` contracted, `16` intermediate, `26` full), `EI/h`
  stiffness, `2ζ√(k·J)` damping, `ζ = 0.70`, at the `2 ms` substep.
- `tests/mujoco/simulation/hardware_definition/test_articulation_motion.py`
  asserts at least 20 monotonically progressing non-terminal samples per axis,
  landing within `0.01 rad` or `0.01 m`, inside the joint limit, below the
  residual speed, with roll and pitch within 5 degrees and base drift below
  `0.02 m`.
- `tests/mujoco/simulation/hardware_definition/test_elastic_mast.py` asserts the
  static tip deflection at `6.5 m` reach under the `5 N` reference load is
  within 20 % of `0.1127 m`, stays inside the recorded curvature and deflection
  bounds, and recovers within `0.010 m` and `0.010 m/s` of its gravity
  equilibrium in the recorded recovery time.
- Extend the interactive drive entry point with the `MastTarget` keys: `i`/`k`
  elevation, `j`/`l` yaw, and `u`/`o` extension. The owner articulates the mast
  from the keyboard, through the same runtime and actuator command path. The
  outriggers deploy through the case setup the runtime already owns; if the
  runtime gains a manual outrigger binding, it uses the same path.
- The backend-neutral articulation, elastic-mast, and runtime-elastic-mast entry
  points (paths per Open question 1). They are the scripted measurements that
  support the interactive articulation case.

Out of scope:

- The brush, the cleaning pose, and the base-brake question the benchmark
  raised. The base creeping under brush load is measured there; if it still
  occurs on the approved beam, it becomes its own measured action rather than a
  silent gain.

Acceptance:

- Both tests pass at the recorded revision and seed.
- The owner drives the chassis, then articulates yaw, elevation, and extension
  from the keyboard, and watches both outriggers deploy in the same run. The
  axes move monotonically to their targets, stay inside their limits, and
  settle. This is the manual acceptance; the scripted articulation and mast runs
  are the supporting measurement.
- [Hardware-definition verification](../../docs/simulation/hardware-definition/verification.md)
  and
  [command-authorization verification](../../docs/runtime/features/command-authorization/verification.md)
  name the entry points, seeds, and output directories for the articulation and
  passive-mast-bending cases. The owner records a verdict; a green test only
  closes the envelope.
- The PR records the degree-of-freedom count (`53` for the URDF mast, `91` for
  the 26-segment beam in the benchmark), the step time at `2 ms`, and the
  stability result. If the beam is unstable at `2 ms` on the production scene,
  the PR records the experiment and stops for an owner decision; it does not
  quietly move the substep.

## MJ-1c - The compliant brush and the mechanism review

Goal: the cleaning head carries one bounded compliant contact volume and the
created geometry and motion are reviewed.

In scope:

- Choose the brush representation by measurement: a tuft array or a flex body.
  The benchmark's tuft array produced `0.5` to `1.0 mm` of compression on the
  five-section URDF mast and `6.4 mm` on the 26-segment beam; the requirement is
  `0.002` to `0.020 m`. The 26-segment beam is the accepted representation, so
  the tuft array is the default and the flex body is the alternative if the tuft
  array cannot meet the hold and recovery bounds. The decision is recorded in
  the owning hardware-definition ADR and data model before the code lands.
- `tests/mujoco/simulation/hardware_definition/test_brush_contact.py` asserts
  compression between `0.002 m` and `0.020 m`, at least `0.002 m` carrier
  clearance, no penetration, a finite attached hold, and recovery within
  `0.002 m` of rest within `1.0 s`.
- The geometry and motion review (`ROB-005`): exterior views at known scale,
  semantic and collision passes, minimum, middle, and maximum articulation
  poses, and start, intermediate, and stop frames. A revision change invalidates
  the earlier review. The review renders the physics geometry or the OpenUSD
  stage through the bounds check; a review image that shows geometry the solver
  did not use is a defect in the review image.
- The backend-neutral brush and robot-render entry points (paths per Open
  question 1). If the brush or water case needs an interactive trigger, extend
  the same drive entry point with the existing `WaterSetCommand`; do not add a
  second input path.

Out of scope:

- Individual bristles, cleaning quality, and water. The brush is one bounded
  compliant volume.

Acceptance:

- The brush test passes on the shipped representation.
- [Hardware-definition verification](../../docs/simulation/hardware-definition/verification.md)
  names the brush-contact case, the entry point, and the output directory. The
  owner runs it and records a verdict.
- The owner reviews the created geometry and motion (`ROB-005`) and either
  accepts it or names a correction. That review is the manual acceptance; a
  test does not substitute for it.
- The PR records the measured compression, contact count, step cost, and memory
  that chose the representation.

## MJ-2a - Pane cleaning on MuJoCo, first motion-backed acceptance

Goal: autonomous pane cleaning runs on the accepted MuJoCo robot and produces
the first recorded cleaning result.

In scope:

- Establish `CLN-005`; this is not a rerun. No motion-backed cleaning acceptance
  has passed. The July 2026 ground-floor pass (`#233`, which contains `#232`)
  was closed unmerged, ran on the placeholder robot that M3-R1 replaced, and its
  own description reports the second floor at 9 of 32 strokes, the wind
  unplumbed, and a target carrying no soil. Its multi-setup repositioning was
  documented, not executed across two setups, and its
  `measured_executed_coverage_ratio` was runtime-reported and was never
  independently reproduced. The in-repo `run_single_pane_scenario` is a
  `FakeEnvironment` policy-workflow check that asserts `coverage_ratio == 1.0`;
  it is not cleaning.
- Port the simulator-neutral lines the cleaning todo names from
  `archive/2026-07/pr-233-m5-ground-floor`:
  `policy/features/cleaning/base_standoff.py`, `mounted_clearance.py`,
  `window_coverage.py`, and the cleaning contracts. Do not port the Genesis
  contact tuning. Add the reach-feasibility gate that no earlier attempt
  contained, so an unreachable window is refused instead of swept.
- Use a scene where the brush pose is valid. The benchmark's brush-contact probe
  found real contact on seed 801 and no valid pose on seed 811; neither probe is
  a cleaning pass. Do not claim a cleaning result where the placement is
  invalid.
- Use the brush that ships, not the benchmark's stand-in. The benchmark's tuft
  array is not the Genesis brush, so the contact checks are re-expressed and
  re-measured on the accepted representation.
- Record the result as the first acceptance. The July attempt is history and a
  source of policy code, not a regression reference.

Out of scope:

- A new cleaning planner beyond the ported deterministic workflow, policy
  weights, and the qualification suite.

Acceptance:

- One recorded pane pass on MuJoCo, with the case table, parameters, and output
  under `artifacts/verification/`.
- [Cleaning verification](../../docs/policy/features/cleaning/verification.md)
  changes its `Verdict` from "no entry point" to the backend-neutral entry
  point, its seed and parameters, and the output directory. The owner runs the
  rectangular-pane case and records a verdict; the capability stays open until
  that verdict exists.
- The PR records the step time during contact, the contacts per step, and the
  measured coverage with the method that produced it. A coverage number the
  runtime reports about itself is not independent evidence.

## MJ-2b - Job site navigation on MuJoCo, first motion-backed acceptance

Goal: job site navigation runs on the accepted MuJoCo robot and produces the
first recorded route.

In scope:

- Establish `MOB-008` and `MOB-017`; this is not a rerun. No motion-backed
  navigation acceptance has passed. The in-repo `run_site_navigation_scenario`
  is a `FakeEnvironment` demo, and the Genesis executor is an optional demo
  path, not an accepted result.
- Drive the navigation workflow through the MuJoCo session with wheel targets
  and measured body pose. An injected free-base pose or a fake localization
  update does not satisfy `MOB-008`.
- Re-run the seed-811 route after the ground is fixed. The benchmark's seed-811
  run stopped at `0.76 m` on a ground lip and the follow-up run reared and fell
  at `1.35 m`; neither is a navigation result.
- Record the result as the first acceptance; the earlier demo is history.

Out of scope:

- Narrow-passage mobility, uncertain ground, and the P1/P2 navigation levers.

Acceptance:

- One recorded route on MuJoCo, with the case table, parameters, and output
  under `artifacts/verification/`.
- [Navigation verification](../../docs/policy/features/navigation/verification.md)
  changes its `Verdict` from "no entry point" to the backend-neutral entry
  point, its seed and parameters, and the output directory. The owner runs the
  two-window route case and records a verdict; the capability stays open until
  that verdict exists.
- The PR records the travel, the route, and the step time, and states which
  ground geometry the run used.

## MJ-3a - The scene loading stage on the specification

Goal: a registered scene is verified and built once, from the specification, and
returns the semantic bindings and policy-safe load identity the observation
binding and the episode trace use.

In scope:

- Implement `EnvironmentAdapterBuilder` for MuJoCo and make
  `RegisteredEnvironmentFactory.create` the P0 entry point, as
  [simulation ADR 08](../../docs/simulation/ADR.md#08-one-entry-point-validates-and-builds)
  requires. The Genesis direct-load path stays frozen for the demos until MJ-5;
  it is not the P0 path.
- Verify the three scene artifacts (the manifest, the stage, and the sidecar;
  the asset-closure row leaves with
  [simulation ADR 10](../../docs/simulation/ADR.md#10-a-scene-is-three-files-and-the-openusd-stage-is-self-contained)),
  the revisions, and the spawn; build from `ResidentialSceneSpec`, not from the
  OpenUSD stage; attach the prepared O7 and O8 assets by semantic id; reset to
  the validated spawn and the declared initial values; settle; return one
  `ResidentialRuntimeBinding` per semantic id and the policy-safe load identity.
- Close the load-result contract gap. `ResidentialRuntimeBinding` and
  `ResidentialLoadResult` live inside
  `simulation/genesis/environment/loading.py`, and `EnvironmentSession` exposes
  only `EnvironmentIdentity`; the MuJoCo package must not import either of them.
  Move the neutral binding and the policy-safe identity fields (stage and
  sidecar inventories, runtime-mapping revision and digest, sensor-rig revision,
  scene id, calibration) to a neutral simulation module, and have the builder
  and session produce them. The raw semantic-to-entity mapping stays inside the
  backend; the observation binding reads semantic ids from
  `SimulationObservation`, not indexes. This is the contract MJ-3b consumes.
- Add the per-semantic-id bounds comparison between the specification and the
  OpenUSD stage. The existing `parity.py` is a five-prim fixture with a `1e-6 m`
  AABB tolerance; the generated-scene counterpart is new, and a mismatch is
  refused with a reason code. This is the check that keeps a review image
  honest when physics no longer reads the stage.
- Test the refusals: a tampered artifact, a stale revision, an unknown spawn,
  and a bounds mismatch. Test that every semantic id reaches exactly one entity
  and that no backend index crosses the contract.

Out of scope:

- The policy observation binding and the episode recording, which are MJ-3b.
- Deleting the Genesis loader, which is MJ-5.

Acceptance:

- A generated scene goes through the factory and returns a live session; a
  tampered scene is refused before the backend starts.
- The bounds check refuses a stage that disagrees with the specification.
- The PR records load time and memory, and compares them with the benchmark's
  `4.4` to `7.4 ms` compile and `129 MB` process figure on the same class of
  machine.

## MJ-3b - The policy observation binding and one recorded episode

Goal: a generated scene produces measured policy observations and a recorded
episode end to end.

In scope:

- Drive the existing observation binding from the MuJoCo session: measured
  runtime state, source identity, camera channels (or explicit `MISSING` states
  with reason codes when a camera is not captured), and the episode trace and
  job record.
- If the simulation loop's published entry point exists by then, call it. If it
  does not, the test calls the same binding and recording functions; it does not
  add a second loop. The loop is the build order's step 3 and its own ledger
  row.
- Test one recorded episode with a fixed-rule or scripted sequence: the trace
  replays, the job record is written, and a missing or stale sensor is recorded
  as a refusal rather than repaired.

Out of scope:

- Model-backed policy, the qualification suite, and the counted job attempt.

Acceptance:

- One generated scene produces measured policy observations and a recorded
  episode end to end on MuJoCo.
- A missing sensor channel is visible in the record, not filled from a fallback.
- The PR records the per-tick cost of binding and recording outside the physics
  substep.

## MJ-4 - CI tier rules and budgets

Goal: the MuJoCo tier replaces the Genesis-era test machinery in CI, with
measured budgets rather than inherited ones.

In scope:

- Add the MuJoCo row to
  [the tiers](../../docs/general-architecture/testing.md): owning document,
  worker count, timeout, lifecycle, and generated-output budget. Measure the
  per-phase time on the CI runner, not on the developer laptop, and set the
  budget from that measurement.
- Confirm the `100 Hz` mechanism and safety rate on five `2 ms` MuJoCo substeps,
  and write the measured per-tick cost in the testing document.
- Replace or delete whatever Genesis-era machinery remains - lifecycle budgets,
  SDF resolution budgets, terrain proxy, and culling rules. Nothing is ported
  without a measured need.
- Keep the `pyrefly` sub-config for the legacy Genesis adapter until MJ-5; the
  MuJoCo package is typed and needs no exemption. If MuJoCo's own types force
  one, it is narrow, named, and may only shrink.
- Keep the MuJoCo tier off the pre-commit hook and out of the general tier; it
  is a separate CI job with its own budget.

Out of scope:

- Genesis removal, which is MJ-5.
- A performance claim. The budget is a failure containment, not a target.

Acceptance:

- The MuJoCo CI job runs the tier and fails on the measured budget.
- `docs/general-architecture/testing.md` and
  `docs/general-architecture/ci-cd.md` name the tier, its install, and its
  budget.
- The PR records the runner, the phase times, and the per-tick cost.

## MJ-5 - Genesis removal

Goal: Genesis is gone and MuJoCo is the only simulator.

In scope:

- Delete `src/robot_cleaner/simulation/genesis/`, the remaining tests that still
  import it, its scripts, the `genesis-world` dependency, the Genesis pyrefly
  sub-config, and the Genesis import-boundary entry. The `sim` extra becomes
  `mujoco==3.17.0`, the temporary `mujoco` extra is removed, the CI job installs
  `--extra sim`, and `check_dependency_extras.py` moves `mujoco` ownership from
  the temporary extra to `sim`.
- Delete the Genesis-only scripts, including `drive_genesis_robot.py`,
  `evaluate_genesis_*`, `demonstrate_genesis_*`, and `render_genesis_robot.py`,
  after their backend-neutral replacements are the acceptance entry points.
- Remove any direct-load path that bypasses `RegisteredEnvironmentFactory`. The
  factory path is the only way a P0 job constructs a session.
- Update every document that still says Genesis is runnable. Historical results
  stay in the experiment records; a historical result is not a runnable path.
- Close the developer-loop leftovers that wait for this step: the `sim` extra
  and the dead runner label.

Out of scope:

- Rewriting history. Recorded Genesis results stay as records.

Acceptance:

- `rg -i genesis src scripts tests pyproject.toml uv.lock` returns nothing. A
  document may keep a historical mention; a runnable path may not.
- `uv sync --locked --extra sim`, the full test tiers, the MuJoCo tier, and the
  repository checks pass.
- The mechanism, cleaning, navigation, loading, and observation-binding gates
  have passed on MuJoCo.

**Gate:** MJ-2a, MJ-2b, MJ-3a, MJ-3b, and MJ-4 pass first. If the thesis still
needs the frozen Genesis backend, MJ-5 waits; the technical migration is
complete at MJ-4.

## Docs consequences

The plan is deleted when the initiative closes; these edits are how the
decisions survive it.

| Document | Change | PR |
| --- | --- | --- |
| [development plan](../../docs/development-plan.md#the-build-order) | Note that step 6 is MuJoCo-only and that M3, M5, and M7 sit behind MJ-0 to MJ-2 | before MJ-0 |
| [development context](../../docs/development-context.md) | Move the backend from "not started" to the package, then to the mechanism result, then to the migration; record the first cleaning and navigation acceptance | MJ-0, MJ-1a, MJ-2a, MJ-2b, MJ-5 |
| [MuJoCo backend](../../docs/simulation/backend-mujoco.md) | The package exists; the 26-segment beam is named; the "reruns measured on Genesis" sentence becomes "first motion-backed acceptance"; the migration order closes | MJ-0, MJ-1b, before MJ-2, MJ-5 |
| [simulation architecture](../../docs/simulation/architecture.md) | The loading flow uses `RegisteredEnvironmentFactory.create` and builds from the specification | MJ-3a |
| [hardware-definition testing](../../docs/simulation/hardware-definition/testing.md) | The mechanism entry points become runnable on MuJoCo, with their seeds and bounds | MJ-1a, MJ-1b, MJ-1c |
| [command-authorization verification](../../docs/runtime/features/command-authorization/verification.md) | The interactive drive entry point replaces the Genesis `drive_genesis_robot.py` reference; the approval and refusal cases are reached by keyboard driving | MJ-1a, MJ-1b |
| [control-loop testing](../../docs/runtime/features/control-loop/testing.md) | The key-to-target mapping and held-key test is named against the backend-neutral drive entry point | MJ-1a |
| [hardware-definition verification](../../docs/simulation/hardware-definition/verification.md) | The wheel, stopping, articulation, brush, and passive-mast cases name the entry points, seeds, output directories, and verdict location | MJ-1a, MJ-1b, MJ-1c |
| [testing](../../docs/general-architecture/testing.md) | The MuJoCo tier, its owning document, and its measured budget | MJ-0, MJ-4 |
| [CI and CD](../../docs/general-architecture/ci-cd.md) | The MuJoCo job and its install | MJ-4 |
| [stack](../../docs/general-architecture/stack.md) | The pinned `mujoco==3.17.0` dependency and the extra | MJ-0 |
| [file trees](../../docs/general-architecture/file-trees.md) | `simulation/mujoco/` and the `tests/mujoco/` tier | MJ-0 |
| [simulation todo](../../docs/simulation/todo.md) | The package, motion-backed acceptance, CI, and removal rows close; "reruns" becomes "first acceptance"; the benchmark-builder row closes with MJ-0 | as each lands |
| [cleaning todo](../../docs/policy/features/cleaning/todo.md) | The July 2026 port row closes when the simulator-neutral lines are ported; the reach-feasibility gate is added | MJ-2a |
| [policy testing](../../docs/policy/features/cleaning/testing.md) | The first motion-backed cleaning acceptance is named with its seed; the fake-environment scenario is not evidence | MJ-2a |
| [cleaning verification](../../docs/policy/features/cleaning/verification.md) | The `Verdict` names the entry point, output, and owner verdict instead of "no entry point" | MJ-2a |
| [navigation testing](../../docs/policy/features/navigation/testing.md) | The first motion-backed navigation acceptance is named with its seed; the demo path is not evidence | MJ-2b |
| [navigation verification](../../docs/policy/features/navigation/verification.md) | The `Verdict` names the entry point, output, and owner verdict instead of "no entry point"; `file-trees.md` lists the document | MJ-2b |
| [terrain todo](../../docs/simulation/scene/features/terrain/todo.md) | The terrain-authority row closes before MJ-0 | before MJ-0 |
| [experiments](../../docs/simulation/experiments/) | One dated record for the production-scene compile and step measurement | MJ-0, MJ-1b |

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Terrain membership slips and the migration ports the benchmark's ground lips | Treat it as a hard precondition; MJ-0's scene test asserts a ground material is a declared region or an explicit structure. |
| The brush choice becomes a design project | Time-box it in MJ-1c; the tuft array is the default because the 26-segment beam already measured `6.4 mm`, inside the `0.002` to `0.020 m` requirement. |
| The 26-segment beam is unstable at `2 ms` on a production scene | The benchmark says it is stable at `2 ms`; if the production scene disagrees, record the experiment and stop for an owner decision. Do not change the substep silently. |
| The plan treats cleaning and navigation as reruns of accepted results | They are first acceptance. The July 2026 cleaning pass was closed unmerged on the placeholder robot, and the in-repo checks use a fake environment. Port only the named simulator-neutral lines and record the first motion-backed result. |
| A green test is read as acceptance | The step closes only on the owner's verdict in the feature's `verification.md`. A PR may merge with the verdict pending, but it must name the waiting case and the capability stays open. |
| The keyboard drive loop is treated as a developer convenience | It is the manual acceptance surface for steps 4 and 6. Port it in MJ-1a, extend it in MJ-1b, and keep it on the runtime and actuator command path; a scripted trace is supporting evidence, not the acceptance. |
| The migration becomes a second scene builder | Extract the benchmark builder into the package and delete the old mapping; one semantic id to one entity, one builder. |
| Contact tuning becomes per-scene | One versioned parameter set; a second tuning of the same mechanism is refused. |
| The tier becomes slow or memory-heavy | Set the budget from the CI runner measurement, not the laptop; keep rendering out of the gate; measure setup separately. |
| Genesis is deleted while the thesis still needs it | MJ-5 is gated on the thesis schedule; the technical gate is MJ-4. |
| A backend index leaks into a policy or runtime record | The binding test maps every semantic id once and the contracts carry semantic ids, not indexes. |
| Rendering and physics diverge | The bounds check in MJ-3a compares the specification and the stage per semantic id; a review image that shows geometry the solver did not use is a review defect. |
| The plan is read as authorization to start now | The status line and the trigger are explicit: code-restructure PR 13 first, and terrain membership before MJ-0. |

## Open questions

1. **Where do the backend-neutral entry points live?** Hardware ADR 09 names
   `scripts/robot/evaluate_wheel_motion.py` and the other five; the verification
   rule puts an entry point at
   `scripts/manual-verification/<epic>/.../<feature>/`
   ([visual acceptance](../../docs/general-architecture/verification.md#visual-acceptance)).
   *Recommendation:* follow the verification rule and update ADR 09's sentence
   in the same PR that creates the first entry point. The ADR names the
   capability; the directory is the repository convention.
2. **Does MJ-5 wait for the thesis?** The thesis plan keeps the frozen Genesis
   backend for its runs. The migration's technical gate is complete at MJ-4, but
   MJ-5 deletes Genesis. *Recommendation:* let MJ-5 wait; do not delete a
   backend the thesis still runs, and do not let the wait hold MJ-0 to MJ-4.
3. **Is the `mujoco` dependency a separate extra during the transition?**
   *Recommendation:* yes, a separate `mujoco` extra, because the Genesis demos
   and the MuJoCo tier need different installs and installing both simulators in
   every sim job hides which one a tier uses. At MJ-5, `sim` becomes the MuJoCo
   extra and the temporary `mujoco` extra is removed, so every documented
   `--extra sim` invocation keeps working.
4. **How is the build-order slide written?** *Recommendation:* a note on step 6
   and on the M3/M5/M7 acceptance sentences, not a renumbering. Renumbering
   invalidates every reference and changes no order of work.
5. **Where does the policy-safe load identity live?** `EnvironmentSession`
   exposes only `EnvironmentIdentity`, while the observation binding needs the
   stage and sidecar inventories, the runtime-mapping digest, the sensor-rig
   revision, the scene id, and the calibration. *Recommendation:* give the
   session one `EnvironmentLoadIdentity` property carrying only those fields;
   the raw semantic-to-entity mapping stays inside the backend. The
   alternative - a separate load record beside the session - is a second object
   every caller must pass around for no policy-visible gain.

## Order and handoff

Merge order:

```text
docs slide ─┐
terrain ────┴─ MJ-0 ─┬─ MJ-1a ─────────────── MJ-2b
                     └─ MJ-1b ─ MJ-1c ─┬─ MJ-2a
                                       └─ MJ-3a ─ MJ-3b ─ MJ-4 ─ MJ-5
```

- MJ-0 first. It establishes the package, the tier, and the measurement habit.
- MJ-1a and MJ-1b can overlap after MJ-0; they touch different mechanism axes.
  MJ-1c follows both, because the brush test needs the mast placement and the
  base hold.
- MJ-2a follows MJ-1c. MJ-2b follows MJ-1a and the terrain fix. They can
  overlap.
- MJ-3a follows MJ-1c; MJ-3b follows MJ-3a. MJ-3a and MJ-2a can overlap once the
  package builder is stable, but the loading path is not a place to absorb a
  mechanism change.
- MJ-4 follows MJ-3b, because it measures the tier that exists.
- MJ-5 last, and only after the gate and the thesis answer.

Every mechanism, cleaning, and navigation PR has a manual-acceptance checkpoint.
The next code PR may start while a verdict is pending, but the milestone does
not close, and MJ-5 does not start, until every verdict is recorded in the
owning `verification.md`.

What the next agent must not break:

- **No MJCF.** The URDF is the single robot description; MuJoCo settings are
  added in `MjSpec` at build time.
- **No second scene builder.** The benchmark is a harness over the package
  builder, not a parallel mapping.
- **No direct base velocity and no pose setters.** Accepted motion comes from
  actuators and contact.
- **No simulator import outside the backend package.** Policy and runtime read
  semantic ids and measured values.
- **No Genesis acceptance.** A Genesis result is a historical record, not
  acceptance. Where no accepted result exists, there is nothing to regress; the
  July 2026 branch is a source of simulator-neutral code, not a reference.
- **No silent step change.** The `2 ms` substep is a stability bound and the
  `0.01 s` tick is the control rate; changing either is a decision, not a fix.
- **No second tuning.** One versioned parameter set per mechanism.
- **No unmeasured budget.** A tier budget, a scene build, or a solver change
  arrives with its measurement and its machine.

Definition of done:

- MuJoCo is the only simulator in `src/`, `scripts/`, `tests/`, and the lock.
- A registered scene builds from the specification through the one factory
  entry point, resets settled, steps, and returns measured observations.
- The owner can drive the MuJoCo robot interactively from the keyboard through
  the runtime, for the chassis and mast, and observes the outriggers deploy; the
  entry point is not only a scripted harness.
- The robot moves through wheel contact, articulates, bends passively, and
  carries the accepted brush, each with a recorded result.
- Pane cleaning and job site navigation have their first motion-backed
  acceptance recorded on MuJoCo; no earlier Genesis pass is cited as a result.
- Each mechanism, cleaning, and navigation capability carries the owner's
  verdict in its `verification.md`; a green test is not the acceptance.
- The policy observation binding produces a recorded episode from a generated
  scene.
- The MuJoCo tier runs in CI with a measured budget.
- The canonical documents no longer describe Genesis as the runnable backend,
  and the historical results are kept as records.
