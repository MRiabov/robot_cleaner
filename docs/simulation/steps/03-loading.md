# Scene loading stage

Building an admitted scene and the robot inside the simulator backend, and
returning the mapping that lets every later record name a measured entity.

## Purpose

Loading is where data becomes physics. It creates the OpenUSD stage in the
backend, one native terrain from the scene's height map, the collision aggregate
for static scene objects, and one articulated robot at the admitted spawn. It
then proves that every semantic id in the sidecar resolved to the entity it was
supposed to resolve to, and reports the whole binding.

Nothing downstream may build the scene again. A scene that is loaded twice in
one run gives two mappings for one episode, and the trace refuses it.

## Trigger

`EnvironmentFactoryValidation` accepted, with one resolved spawn candidate id.

## Pre

- Admission passed for this exact request and this exact set of scene artifacts.
- The backend package for the selected simulator is importable.
- The robot revision in the spawn's initial runtime state snapshot equals the
  robot revision in the scene manifest.
- The registration's spawn choices re-derive from the manifest itself, so a
  serialized spawn id cannot outlive the scene it came from.

## Reads

- `environment-registration.json` and, through it, the scene manifest, the
  OpenUSD stage, the OpenUSD stage sidecar, and the asset closure.
- The admitted spawn candidate: its job site frame position, its quaternion, and
  its initial actuator values keyed by semantic actuator id.

## Loads

- The OpenUSD stage through the role-aware loader, as one scene built once.
- One native terrain entity from the scene's single terrain height map, with
  every terrain-bound semantic aliased to it.
- One collision aggregate for the static collidable scene objects, with one
  member link and one geometry per semantic id.
- The canonical URDF robot, followed by the declared initial joint positions and
  zero velocities.

## Must not

- Re-export, repair, relocate, or re-choose anything. Loading reads the admitted
  scene and the admitted spawn; a scene that does not build is a refusal.
- Create a second terrain, a ground plane, or a per-region ground body.
- Turn a visual-only scene object into a rigid body, or make a reachable scene
  object visual-only, to make the build cheaper.
- Expose a backend entity index, name, or class outside the backend package. The
  binding carries semantic ids and the recorded runtime locator.
- Step before the scene is complete, or write a free-base pose or a joint
  position after reset. Initial positions are applied as part of the reset, not
  as motion.

## Do

`load_registered_residential_bundle` in
`src/robot_cleaner/simulation/genesis/environment/loading.py` is the entry point
for the current backend:

1. `load_residential_registration_manifest` reloads the registration and
   re-derives its spawn choices from the neutral manifest, so a tampered or
   stale registration is refused here rather than trusted.
2. `_load_specification` and `_resolved_candidate` resolve the admitted spawn
   candidate id against the manifest.
3. `build_usd_fixture_scene` imports the OpenUSD stage and returns its semantic
   id mapping, with the scene not yet built.
4. static collidable scene objects are added to one collision aggregate, and one
   native terrain entity is created from the height map.
5. `add_residential_runtime_robot` adds the URDF robot at the candidate's job
   site frame position and quaternion, and applies the declared initial joint
   positions.
6. `_validated_bindings` checks the mapping set, every mapping path, every
   entity name, and every entity type against the sidecar, and returns one
   `ResidentialRuntimeBinding` per semantic id.
7. `bind_loaded_residential_runtime` transfers the built scene to the runtime
   adapter as a prebuilt assembly, so the adapter resets and steps it without
   initialising a second scene.

## Persist

The scene itself is in memory and is owned by the caller, which destroys it when
the run ends. The readable record is the report the load recipe writes,
`load-report.json` from `scripts/environment/load_residential_source.py`: the
source digests, the terrain digest, the spawn id, the entity counts, the runtime
mapping digest, the build duration, and the claims the run does not make.

## Fail

- A registration whose spawn choices no longer derive from the manifest raises
  `SPAWN_SOURCE_MISMATCH`; an unreadable or invalid registration raises
  `NEUTRAL_MANIFEST_MISMATCH`.
- A spawn id that the registration does not list raises
  `LOAD_SPAWN_NOT_ADMITTED`, and one that is listed but not qualified in the
  manifest raises `LOAD_SPAWN_SOURCE_MISMATCH`; both are refused before the
  scene is created.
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

`ResidentialLoadResult`: the scene, the terrain entity, the robot entity, one
`ResidentialRuntimeBinding` per semantic id, the resolved spawn id, the digests
of the initial runtime state snapshot and the terrain height map, the
resolved-stage and sidecar inventory digests, the runtime mapping revision and
digest, the sensor rig revision, the scene id, the created entities, and the
camera calibrations when a sensor rig was attached.

Binding a load result to the runtime gives an `EnvironmentSession`, which
resets, observes, steps, and executes actuator commands. In the residential
scene the step is `0.01 s` with three solver substeps and the reset settles for
`1.5 s`.

## Invariants

- One admitted scene produces one backend scene, and that scene is built once
  per run.
- Exactly one native terrain entity exists, and exactly one entity carries the
  static collidable aggregate.
- Every semantic id in the sidecar has exactly one binding, and every binding
  names the prim path the sidecar records.
- Interaction roles survive loading unchanged: visual-only content is not in the
  rigid solver, and reachable content is.
- The initial runtime state snapshot is the declared one, with zero velocities,
  and the first step is the first advance of simulation time.
- The runtime mapping digest is computed once and reused by every report about
  this scene.
