# Scene loading stage

Deciding whether the scene artifacts a caller holds are the scene it named, and
then building that scene inside the simulator backend. It is the only entry
point from scene artifacts to physics: nothing else validates a scene, and
nothing else builds one.

## Purpose

Loading is where data becomes physics. It first refuses a scene that is not the
one that was registered — a mismatched hash, an unknown revision set, a spawn
the scene did not qualify — before any backend starts, because a scene that is
wrong at this point must cost nothing: no initialisation, no partial build, no
half-loaded scene to clean up. It then creates the terrain, the collision
aggregate, the scene objects, and one articulated robot at the resolved spawn,
and proves that every semantic id in the sidecar resolved to the entity it was
supposed to resolve to.

The checks run once, against the set of scene artifacts, and the parsed manifest
and sidecar are handed on instead of re-read. The OpenUSD stage is hashed and
never traversed again: its bytes are its identity, and the inventory was
validated where the sidecar was parsed
([general ADR 04](../../general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail)).

One call does both. A separate validation step was removed because it was a
gate that no job passed through, and the loader re-derived most of its checks
anyway ([simulation ADR 08](../ADR.md#08-one-entry-point-validates-and-builds)).

Nothing downstream may build the scene again. A scene that is loaded twice in
one run gives two mappings for one episode, and the trace refuses it.

## Trigger

A caller asks for a run and supplies an `EnvironmentFactoryRequest`: the scene
manifest, the other scene artifacts, the revision set, a simulation seed, and an
optional requested spawn candidate id.

## Pre

- The scene artifacts exist at the locations the registration names.
- The registration names at least one scene and the revision set it supports.
- The caller has not started a backend, created a scene, or written into the
  scene artifacts directory.

## Reads

- `environment-registration.json`, written by the scene assembly stage: the
  scene artifacts, their exact content hashes, and the revision set. It names
  the files, not the scene, and it does not copy the spawn list.
- The neutral manifest, the OpenUSD stage, and the OpenUSD stage sidecar, each
  by location and exact content hash.
- The spawn candidate ids and the default from the manifest's access plan.
- The resolved-stage inventory from the sidecar, and the supported revision set
  the loader owns.

## Loads

- The scene from the specification, built once: the terrain, the collidable
  aggregate, the scene objects, and the robot. The legacy Genesis loader builds
  the same scene from the OpenUSD stage
  ([simulation ADR 07](../ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)).
- One native terrain entity from the scene's single terrain height map, with
  every scene object the specification declares a terrain region aliased to it.
- One collision aggregate for the static collidable scene objects, with one
  member link and one geometry per semantic id.
- The canonical URDF robot, followed by the declared initial joint positions and
  zero velocities.

## Must not

- Start a backend, create a scene, or step simulation before the request is
  validated. Validation is a decision, not a build.
- Parse OpenUSD geometry to decide whether the scene is acceptable; the
  resolved-stage inventory and the sidecar carry what validation needs.
- Re-export, repair, relocate, or pad a missing file. A missing file is a
  refusal.
- Accept a spawn that the manifest's access plan does not list, or fall back to
  the default when the requested id is wrong.
- Trust a path over a hash: a file that hashes differently is a different file,
  whatever its name.
- Traverse the OpenUSD stage to confirm what its own hash and its parsed sidecar
  already bind, or parse the same file twice in one run.
- Re-check a field the builder copied from the sidecar. The binding check
  compares built transforms, bounds, and roles, not the values it just wrote.
- Create a second terrain, a ground plane, or a per-region ground body.
- Turn a visual-only scene object into a rigid body, or make a reachable scene
  object visual-only, to make the build cheaper.
- Expose a backend entity index, name, or class outside the backend package. The
  binding carries semantic ids and the recorded runtime locator.
- Step before the scene is complete, or write a free-base pose or a joint
  position after reset. Initial positions are applied as part of the reset, not
  as motion.

## Do

Validation comes first, and the same function that validates a request is the
one that receives it to build. `RegisteredEnvironmentFactory` in
`src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py` returns one
`EnvironmentFactoryValidation`:

1. `validate` finds the registration that names the request's neutral
   manifest, compares each artifact reference in the request against the
   bundled one, and calls `FilesystemArtifactVerifier.verify`, which hashes each
   of the three files, checks the sidecar against its own recorded inventory and
   resolver context, and returns a rejection for every disagreement rather than
   stopping at the first. It parses the manifest and the sidecar once and
   returns them with the validation, so no consumer parses them again.
2. It compares the request's `EnvironmentRevisionBundle` against the supported
   set the loader owns, checks the recorded loader revision against the loader
   that is running, and resolves the requested spawn candidate id against the
   manifest's access plan, using the default only when the request asks for no
   candidate. The spawn list is not copied into a second file, so there is no
   second copy to disagree with.
3. Only an accepted validation reaches the builder.
   `load_registered_residential_bundle` in
   `src/robot_cleaner/simulation/genesis/environment/loading.py` is the entry
   point for the current backend: it takes the validated manifest and spawn from
   the validation, imports the OpenUSD stage on the legacy Genesis path, adds
   the static collidable scene objects to one collision aggregate, creates one
   native terrain entity from the height map, adds the URDF robot at the
   candidate's job site frame position and quaternion, applies the declared
   initial joint positions, and checks the mapping set and every mapping path
   against the sidecar. It then compares each built entity's transform, bounds,
   and interaction role with what the sidecar declared, which is the part a
   parse cannot know.
4. `bind_loaded_residential_runtime` transfers the built scene to the runtime
   adapter as a prebuilt assembly, so the adapter resets and steps it without
   initialising a second scene.

## Persist

Nothing is written by validation; the `EnvironmentFactoryValidation` it returns
is the result, and the caller keeps it with the run it is about to start.

The scene itself is in memory and is owned by the caller, which destroys it when
the run ends. The readable result is the report the load invocation writes,
`load-report.json` from `scripts/environment/load_residential_source.py`: the
source digests, the terrain digest, the spawn id, the entity counts, the runtime
mapping digest, the build duration, and the claims the run does not make.

## Fail

- A missing or mismatched file raises `STAGE_ARTIFACT_MISMATCH` or
  `STAGE_INVENTORY_MISMATCH`, one per disagreeing file, before a backend starts.
- A sidecar claim that disagrees with the resolved-stage inventory raises
  `STAGE_INVENTORY_MISMATCH`; a loader revision the scene was not registered for
  raises `LOADER_REVISION_MISMATCH`; an unknown revision set raises
  `UNSUPPORTED_REVISIONS`.
- An unreadable registration, or one that does not name the requested
  manifest, raises `NEUTRAL_MANIFEST_MISMATCH`.
- A spawn id that the manifest's access plan does not list raises
  `LOAD_SPAWN_NOT_ADMITTED`; a listed spawn whose recorded frame the builder
  cannot resolve raises `LOAD_SPAWN_SOURCE_MISMATCH`. Both are refused before
  the scene is created.
- A robot revision that disagrees with the manifest raises
  `LOAD_ROBOT_REVISION_MISMATCH`.
- A missing, extra, or divergent mapping raises
  `LOAD_RUNTIME_MAPPING_SET_MISMATCH` or
  `LOAD_RUNTIME_MAPPING_PATH_MISMATCH:<semantic id>`.
- A wrong entity name or type raises
  `LOAD_RUNTIME_ENTITY_NAME_MISMATCH:<semantic id>` or
  `LOAD_RUNTIME_ENTITY_KIND_MISMATCH:<semantic id>:<expected>:<actual>`.
- Every failure after the scene exists destroys it before the reason is
  propagated, so a half-built scene is never returned.

## Out

`EnvironmentFactoryValidation`, accepted with one resolved spawn candidate id,
and then `ResidentialLoadResult`: the scene, the terrain entity, the robot
entity, one `ResidentialRuntimeBinding` per semantic id, the resolved spawn id,
the digests of the initial runtime state snapshot and the terrain height map,
the resolved-stage and sidecar inventory digests, the runtime mapping revision
and digest, the sensor rig revision, the scene id, the created entities, and the
camera calibrations when a sensor rig was attached.

Binding a load result to the runtime gives an `EnvironmentSession`, which
resets, observes, steps, and executes actuator commands. In the residential
scene the step is `0.01 s` with three solver substeps and the reset settles for
`1.5 s`.

## Invariants

- Validation precedes the backend. No backend may start, and no scene file may
  be rewritten, before `EnvironmentFactoryValidation.accepted` is true.
- One validated scene produces one backend scene, and that scene is built once
  per run.
- Exactly one native terrain entity exists, and exactly one entity carries the
  static collidable aggregate.
- Every semantic id in the sidecar has exactly one binding, and every binding
  names the prim path the sidecar carries.
- Interaction roles survive loading unchanged: visual-only content is not in the
  rigid solver, and reachable content is.
- The initial runtime state snapshot is the declared one, with zero velocities,
  and the first step is the first advance of simulation time.
- The runtime mapping digest is computed once and reused by every report about
  this scene.
- One load hashes each scene file once, parses the manifest and the sidecar
  once, and never traverses the OpenUSD stage.
