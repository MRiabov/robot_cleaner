# Simulation architecture

How a scene becomes a running job: the contracts a backend implements, the
split that keeps the simulator out of policy and runtime code, the two scene
stages a scene passes through, and what happens when one of them refuses.

## Context

The simulator backend is where a P0 job actually runs. It carries
one generated residential scene with one articulated robot, and at most about
four such scenes run concurrently. That workload is a few large, heterogeneous
job sites rather than thousands of small ones, which is why the backend is a
serial CPU simulator
([simulation ADR 03](ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).

**The contracts are simulator-neutral.** `EnvironmentAdapter` in
`src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py` is the
interface a backend implements: `reset`, `observe`, `step`, `execute_drive`,
`execute_mast`, `execute_water`, `halt_motion`, and `close`. It exchanges
`SimulationObservation`, `SimulationFault`, and the actuator command and result
contracts from
`src/robot_cleaner/runtime/features/command_authorization/models/`, and nothing
else. The backend owns reset, stepping, and simulation time; policy and runtime
code must not assume that wall-clock time has advanced, and the split between
the two rates is in [timing](simulation-loop/timing.md).

**Policy and runtime never import a simulator.** A module that decides what to
clean, or whether an actuator command may run, reads semantic identifiers and
measured values; it never reads a solver index, a tensor, or a backend class.
Each backend lives in its own package — `src/robot_cleaner/simulation/genesis/`
today, `src/robot_cleaner/simulation/mujoco/` when it exists — and that package
is the only place a simulator API may be imported.
`scripts/development/checks/folder_structure/check_import_boundaries.py` refuses
a simulator import anywhere outside its backend package, and by name, for
Genesis and MuJoCo. OpenUSD follows the same rule in the other direction: `pxr`
belongs to `src/robot_cleaner/simulation/infrastructure/openusd/`, which exports
and validates the OpenUSD stage and imports no simulator API.

**A scene crosses into the backend as checked scene artifacts, never as code.**
One scene is a scene manifest, an OpenUSD stage, and an OpenUSD stage sidecar,
each referenced by location and exact content hash. The three travel together,
so a reader cannot fetch one without the others, and the OpenUSD stage is
self-contained, so it resolves no file on another machine. The data models are
in
[io-contracts](steps/io-contracts.md).

**A semantic id names the thing, and only the backend resolves it.** Every scene
object, actuator, sensor, and fault carries an id that we chose and that stays
the same across a rebuild, such as
`house.window.front.centre-east.pane.column.1` or `mast.extension`. The backend
maps those ids onto its own indexes at load time, and those indexes never leave
the backend. A recorded measurement names the semantic id, so a result stays
readable after the scene is rebuilt.

**A scene object collides only when something can reach it.** Every scene object
carries an interaction role: `DYNAMIC_RIGID` moves and can be pushed,
`STATIC_COLLIDABLE` stays put and stops the robot, and `KINEMATIC_VISUAL` is
drawn while nothing collides with it. The role follows reachability by the
robot, the task, or a fault or recovery envelope — not what policy would prefer
to avoid — because a visual-only scene object that the robot can touch would
turn a real collision into an invisible one. Static collidable scene objects may
share one collision aggregate, so the solver sees a handful of bodies instead of
hundreds, provided the sidecar keeps one unambiguous locator per semantic id.

**A renderer never changes simulated behaviour.** A run may render through the
backend's own renderer, an offline renderer behind the prepare, render, and
release contract in
`src/robot_cleaner/simulation/infrastructure/rendering/offline.py`, or not at
all. The renderer consumes the OpenUSD stage and its sidecar one way; it never
writes back, and no physics, safety, or policy decision reads it. Every review
image that claims something about created geometry must be a camera render of
that geometry; a diagram, a projected bound, or a separately drawn illustration
is a debug aid and approves nothing.

**A scene passes through two scene stages.** They are separate because each one
can refuse on its own, and because a failure at one of them must not be repaired
by the next:

1. the [scene assembly stage](steps/01-assembly.md) turns a manifest and a seed
   into a validated `ResidentialSceneSpec` and exports its self-contained
   OpenUSD stage, its sidecar, and the registration;
2. the [scene loading stage](steps/02-loading.md) verifies that the scene
   artifacts are the scene that was registered, then builds the scene, the
   terrain, and the robot in the backend, and returns the semantic-to-runtime
   mapping the policy observation binding and the episode trace both use.

Verification lives inside loading rather than in a step of its own: a separate
validation step ran on no job, and the loader re-derived its checks anyway
([simulation ADR 08](ADR.md#08-one-entry-point-validates-and-builds)).

The content of a scene — terrain, house, openings, garden, neighbourhood, and
imported assets — belongs to the [scene nested epic](scene/README.md). The robot
belongs to [hardware-definition](hardware-definition/README.md).

## Flow

1. A caller supplies a seed, a generation profile, and a frontage grade.
   `ResidentialSceneGenerator.generate` in
   `src/robot_cleaner/simulation/scene/infrastructure/assembly/generation.py`
   returns one `ResidentialSceneSpec`: terrain, topology, house, openings,
   garden, access, spawn candidates, job specification, and the scene objects
   with their semantic ids.
2. `SceneValidator` composes the scene and refuses a missing owner, an
   unreachable required route, a failed scene join, an unintended intersection,
   or a scene object outside its lot, each with a reason code.
3. `write_development_residential_source` in
   `src/robot_cleaner/simulation/infrastructure/openusd/residential_source.py`
   exports the self-contained OpenUSD stage and its sidecar, and writes the
   registration that carries the hash of every file in the scene artifacts.
4. `RegisteredEnvironmentFactory.validate` checks the request: the registered
   manifest, the hash of every file in the scene artifacts, the resolved-stage
   inventory, the sidecar, the supported revisions, and one qualified spawn.
   Nothing is written to disk here.
5. `load_registered_residential_bundle` in
   `src/robot_cleaner/simulation/genesis/environment/loading.py` builds one
   native terrain from the height map, the collision aggregate, and one
   articulated robot at the validated spawn, then applies the declared initial
   actuator positions and zero velocities. The P0 backend builds that scene from
   the specification; the legacy Genesis path builds it from the OpenUSD stage
   and is replaced
   ([simulation ADR 07](ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)).
6. The load result carries one `ResidentialRuntimeBinding` per semantic id, plus
   the digests of the terrain, the initial runtime state snapshot, the runtime
   mapping, and the sensor rig.
7. `EnvironmentSession` resets, observes, steps, and executes actuator commands
   against that scene, and returns `SimulationObservation` values that carry the
   step index and simulation time.
8. The policy observation binding turns a measured runtime state snapshot into a
   `PolicyObservation` with the source identity attached, and the episode trace
   keeps raw step-scoped entries for episode replay.
9. The [simulation loop](simulation-loop/README.md) drives steps 7 and 8 for one
   episode: it repeats the policy observation binding, the policy cycle,
   authorization, execution, and recording until the episode ends, then writes
   the episode trace and job record.

## Failure behaviour

- A scene that fails validation is refused with a reason code and is never
  written as scene artifacts; an invalid scene is not repaired on the way out.
- Loading refuses an unregistered manifest, a hash mismatch, a stale
  resolved-stage inventory, a sidecar disagreement, an unsupported revision, and
  an unqualified spawn. A backend is not started for any of them.
- Loading refuses a missing, extra, duplicated, or wrong-type runtime entity,
  and destroys the partially built scene before it propagates the reason, so an
  incomplete scene can never be handed to the runtime.
- Content outside the task interaction region that arrives as a collidable body,
  or content inside the region that arrives as visual-only, is a refusal rather
  than a warning: either one would make a real contact unobservable.
- An unavailable sensor channel is reported as its own channel state — missing,
  occluded, unsupported, stale, or failed — with a bounded reason and no
  stand-in pixels. A future-dated capture is refused rather than clamped.
- A joint limit, an actuator limit, an invalid or excessive mast deflection, and
  a non-recovering mast produce a `SimulationFault` with the semantic actuator
  id; the runtime turns that into a refusal, not a retry.
- A load, reset, or step that changes the scene identity inside one episode
  makes the trace invalid; the episode is kept as a failure rather than trimmed
  to the part that replays.
