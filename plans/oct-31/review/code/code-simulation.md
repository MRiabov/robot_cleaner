# Simulation code critique

Status (2026-10-31): open. Read-only. Code at `a16402e0`; nothing under `src/`
was changed.

Scope: the backend port, the factory and loading path, simulation time and
stepping, the step loop, the session, and the artifact model. The scene builder
is in [scene](code-scene.md); the policy and runtime sides are in
[policy and runtime](code-policy-runtime.md).

The short answer: the code has two backend abstractions, and neither is the one
the runtime needs. The factory is a test-only path, the Genesis loader is the
real path, and simulation time advances inside command handlers. The MuJoCo
package would be written against this seam, so these are migration blockers,
not cleanup.

## SIMC-1 · The backend contract and the runtime port do not compose

**Severity:** blocker.

**Where:**
`src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py:268`
(`EnvironmentAdapter`), `:291` (`EnvironmentAdapterBuilder`), `:336`
(`EnvironmentSession`);
`src/robot_cleaner/runtime/features/command_authorization/controller.py:44`
(`RuntimeController`);
`src/robot_cleaner/runtime/features/control_loop/contract/simulator_backend.py:13`
(`RuntimeEnvironment`);
`src/robot_cleaner/runtime/features/control_loop/contract/clock.py:6`
(`SimulationClock`).

**What the code does.** The backend contract is:

```text
EnvironmentAdapter: faults, reset, observe, step, execute_drive,
                    execute_mast, execute_water, halt_motion, close
```

The runtime contract is different:

```text
RuntimeEnvironment: execute_drive, execute_mast, execute_mast_velocity,
                    execute_water, halt_motion
```

`EnvironmentSession` has `reset`, `observe`, `step`, `execute`, `terminate`, and
`close`; it has no `execute_drive`, no `execute_mast_velocity`, and no
`halt_motion`. It cannot be passed to `RuntimeController`. It also has no clock,
while the controller requires a separate `SimulationClock`. The Genesis adapter
happens to implement both shapes and carries its own clock, which is why the
current scenarios work.

**Why it matters.** The plan's `MJ-3a` makes
`RegisteredEnvironmentFactory.create` the P0 entry point. That returns an
`EnvironmentSession`. The runtime cannot drive that session, and the keyboard
loop cannot use it. The migration would either bypass the factory again or grow
a second adapter path.

**Recommendation.** Pick one port. The smallest repair is to make
`EnvironmentSession` implement `RuntimeEnvironment` by delegating to its
adapter, add `execute_mast_velocity` to `EnvironmentAdapter`, and expose a
`SimulationClock` (or a `now_s`/`advance` view) from the session. Test
`RuntimeController` against a fake session and against the MuJoCo adapter before
`MJ-3a`.

## SIMC-2 · Command execution advances simulation time

**Severity:** blocker.

**Where:** `src/robot_cleaner/simulation/genesis/runtime/adapter.py:492`
(`execute_drive` calls `self.step()`), `:532` (`execute_mast` passes
`step_once=self._step_once`), `:587` (`execute_mast_velocity` calls
`self.step()`); the rule is in
`docs/simulation/backend-mujoco.md` under "Stepping": "One actuator command does
not step the scene by itself".

**What the code does.** Three command handlers advance time. `execute_water`
does not. The keyboard loop compensates with `steps_already_advanced = 1` and
then steps `CONTROL_PERIOD_S / time_step_s - 1` more; the cleaning and
navigation scenarios call `execute_*` and rely on the hidden step. A MuJoCo
adapter written to the document would not advance time, and the same scenario
would stop moving.

**Why it matters.** The control tick, the safety freshness bound, and the
episode trace all assume one step authority. If a command advances time, the
caller cannot count steps, cannot align the observation, and cannot reproduce
the loop across backends. The benchmark's 100 Hz loop did not rely on this.

**Recommendation.** Make `execute_*` apply targets only. Let the loop call
`step`. Update the Genesis adapter, the keyboard loop, the scenarios, and the
tests together; assert the step count in one test per command. This is a
behaviour change with a migration reason, and it belongs before `MJ-0` or in
`MJ-0`, not in `MJ-3b`.

## SIMC-3 · Validation does not hand the scene to the builder

**Severity:** blocker.

**Where:**
`src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py:438`
(`validate`), `:155` (`EnvironmentFactoryValidation`), `:291`
(`EnvironmentAdapterBuilder.build`);
`src/robot_cleaner/simulation/genesis/environment/loading.py:158`
(`load_registered_residential_bundle`); `docs/simulation/steps/02-loading.md`
("the parsed manifest and sidecar are handed on instead of re-read").

**What the code does.** `RegisteredEnvironmentFactory.validate` checks the
registered manifest digest, the artifact hashes (including the empty asset
closure), the revision bundle, and the qualified spawn. It does not parse the
neutral manifest into a `ResidentialSceneSpec`, and it does not check the
specification's semantic invariants. `EnvironmentFactoryValidation` carries only
`accepted`, `resolved_spawn_candidate_id`, and rejections.
`EnvironmentAdapterBuilder.build(request, resolved_spawn)` gives the builder a
request and a spawn, not a spec. The builder re-reads and re-validates the
manifest. The Genesis loader does the same.

**Why it matters.** A scene with a valid hash and an invalid specification
passes "validation" and fails inside the backend. That is the SIM-2 finding in a
new place: the validation stage exists, but the builder owns the real check. The
MuJoCo builder cannot be a thin builder against this contract; it would
duplicate the loader's parsing and validation.

**Recommendation.** Parse and validate `ResidentialSceneSpec` in `validate`,
include it (or a typed load plan) in the validation result, and pass it to
`build`. Keep the hash checks where they are. Add a test that a valid hash with
a semantic spec fault is refused before the backend is constructed. This is the
"one call validates and builds" decision
([simulation ADR 08](../../../../docs/simulation/ADR.md#08-one-entry-point-validates-and-builds)).

## SIMC-4 · The load result and policy identity live inside the Genesis loader

**Severity:** blocker.

**Where:** `src/robot_cleaner/simulation/genesis/environment/loading.py:106`
(`ResidentialRuntimeBinding`), `:120` (`ResidentialLoadResult`), `:158`
(`load_registered_residential_bundle`);
`src/robot_cleaner/simulation/infrastructure/bindings/observation_binding.py:22`
(`ObservationBindingContext`);
`src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py:122`
(`EnvironmentIdentity`).

**What the code does.** The loader returns a Genesis-specific
`ResidentialLoadResult` with `scene`, `terrain`, `robot`,
`runtime_entities: dict[str, RuntimeEntityProtocol]`, cameras as `object`, and
the binding/digest fields. `ResidentialRuntimeBinding` is a dataclass in the
Genesis package. The observation binding needs
`environment_configuration_digest`, `stage_inventory_digest`,
`sidecar_inventory_digest`, `runtime_mapping_revision`,
`runtime_mapping_digest`, `sensor_rig_revision`, `scene_id`, and calibration.
`EnvironmentSession` exposes only `EnvironmentIdentity`, which has two request
digests.

**Why it matters.** The MuJoCo package may not import Genesis, so it cannot
return this result. `MJ-3b` cannot bind one policy observation from the factory
path without the stage/sidecar/mapping/sensor/calibration identity. The plan
already names the contract gap; the code shows how many fields are in it.

**Recommendation.** Define a neutral `EnvironmentLoadIdentity` and a neutral
semantic binding in a simulator-neutral module; move
`ResidentialRuntimeBinding` and the digest set there; make the session expose
the identity. Keep the raw semantic-to-entity mapping inside the backend. Test
that the MuJoCo session produces a complete binding context without importing
Genesis.

## SIMC-5 · There is no neutral step loop

**Severity:** blocker.

**Where:** `src/robot_cleaner/simulation/genesis/runtime/step_loop.py:1`
(`GenesisStepLoop` and its imports); `docs/simulation/simulation-loop/README.md`
(the contract); `docs/simulation/todo.md` ("The simulation loop").

**What the code does.** `GenesisStepLoop` owns the high-rate order: mechanism
preparation, safety scheduling, safety state transfer, step bookkeeping, viewer
scheduling, and profiling. It imports
`simulation.genesis.runtime.benchmarking`, `.protocols`, `.safety_schedule`,
`.types`, and `.viewer_schedule`. The documented simulation loop has no
implementation; its todo row is still open.

**Why it matters.** The plan's `MJ-3b` says "if the simulation loop's published
entry point exists, call it; if not, the test calls the same binding and
recording functions". There is no neutral loop to call. The MuJoCo adapter would
either inherit `GenesisStepLoop` (impossible after `MJ-5`) or reimplement the
order, which is a second loop and a different cadence. The safety schedule and
profiling hooks are part of the order, not decoration.

**Recommendation.** Extract the loop's order and safety scheduling into a
simulator-neutral module with a small backend protocol, or make the loop the
MuJoCo adapter's explicit responsibility and test the order against the
document. Do not let `MJ-3b` discover this. `RUNC-1` covers the runtime side.

## SIMC-6 · The artifact and session contracts are mid-transition

**Severity:** high.

**Where:**
`src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py:51`
(`EnvironmentArtifactBundle`: `asset_closure`, `resolver_context_digest`,
`usd_loader_revision`), `:373` (`EnvironmentSession.execute` calls `observe`),
`:336` (`EnvironmentSession` lifecycle);
`src/robot_cleaner/simulation/infrastructure/openusd/residential_source.py:34`
(writes `write_asset_closure(closure_path, ())`).

**What the code does.** The artifact bundle still carries the fourth artifact
that
[simulation ADR 10](../../../../docs/simulation/ADR.md#10-a-scene-is-three-files-and-the-openusd-stage-is-self-contained)
deleted, and the writer writes an empty closure. It also carries
`usd_loader_revision` even though the P0 builder is not a USD loader. The
session's `execute` always samples a full `observe()` after the command, so a
command costs a command plus an observation. The session has its own lifecycle
(`EnvironmentOutcome`) while the runtime has `WorkflowState` and `PhysicalMode`.

**Why it matters.** `MJ-3a` would inherit a contract that contradicts the
decisions it implements. The registered scenes pin
`backend_revision="genesis-1.2.2-cpu"` and `usd_loader_revision`, so a MuJoCo
revision is refused by the exact-membership check. The per-command observation
doubles the hot-loop read and hides whether the observation is before or after
the command.

**Recommendation.** In `MJ-3a`, remove the closure and resolver fields, replace
or drop `usd_loader_revision`, regenerate every registered scene's revision
bundle, and add a test that the MuJoCo revision is accepted. Decide whether the
session or the runtime owns lifecycle; the session should be transport, not a
second state machine. Return the observation produced by the step or separate
the command result from the observation.

## What this means for the plan

- `MJ-0` should include `SIMC-1` and `SIMC-2` or depend on a contract-repair PR.
  A package that cannot be driven by `RuntimeController` is not an end-to-end
  package.
- `MJ-3a` is `SIMC-3`, `SIMC-4`, and `SIMC-6` as much as it is a builder.
- `MJ-3b` is `SIMC-5`; the loop is a prerequisite, not a call site.
- `MJ-4` should measure the session's per-command observation, not only the
  solver. The benchmark's 4.5 to 15 times real time is a minimal loop; the
  repository loop has more work per tick.

The plan is right to keep Genesis frozen while this is repaired. The critique's
point is that "frozen" must not mean "the new backend copies its shape".
