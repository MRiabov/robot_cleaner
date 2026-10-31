# Step contracts

The named data models that cross the two edges of the scene build, and the
invariants each edge guarantees. This file is authoritative: a step document
that disagrees with it is wrong.

## Step contracts

| Step | Responsibility | Input data model | Output data model |
| --- | --- | --- | --- |
| 01 scene assembly stage | turn a seed and a generation profile into a validated scene and its checked scene artifacts | `ResidentialGenerationProfile`, a seed, an optional frontage grade | `ResidentialSceneSpec`, `UsdStageSidecar`, `EnvironmentArtifactBundle`, `EnvironmentRevisionBundle` |
| 02 scene loading stage | verify the scene artifacts, the revisions, and the spawn, then build the scene and the robot, and return the semantic-to-runtime mapping | `EnvironmentFactoryRequest` | `EnvironmentFactoryValidation`, `ResidentialLoadResult`, `EnvironmentSession` |

The sequence ends at `EnvironmentSession`. The simulation loop is not a step and
has no contract row here; [the simulation loop](../simulation-loop/README.md)
consumes the session and writes the episode trace and job record.

The scene assembly stage has no single request data model: its input is the
seed, the `ResidentialGenerationProfile`, and the optional frontage grade that
`ResidentialSceneGenerator.generate` accepts. A request data model is not worth
coining until a caller needs to store one.

## Sub-step contracts

| Sub-step | Input | Output | Stored data |
| --- | --- | --- | --- |
| 01a generate | seed, `ResidentialGenerationProfile`, frontage grade | `ResidentialSceneSpec` | `residential-scene.json` |
| 01b validate | `ResidentialSceneSpec` | `SceneValidationReport` | none; a failure is returned, not written |
| 01c export | `ResidentialSceneSpec` | `UsdStageSidecar` | `o6-backyard-access.usda`, `o6-backyard-access.sidecar.json` |
| 01d write the scene artifacts | scene artifacts and revisions | `EnvironmentArtifactBundle`, `EnvironmentRevisionBundle` | `environment-registration.json` |
| 02a hash the files | `EnvironmentArtifactBundle` | `EnvironmentFactoryRejection` for every missing or mismatched file | none |
| 02b check the sidecar | resolved-stage inventory, sidecar | `EnvironmentFactoryRejection` for every disagreement | none |
| 02c resolve the spawn | requested spawn candidate id or the recorded default | resolved spawn candidate id | none |
| 02d build the scene | scene specification, seed | `ResidentialRuntimeBinding` per semantic id | none; held in the load result |
| 02e build the terrain | the scene's one terrain height map | terrain entity and `terrain_heightmap_digest` | none; held in the load result |
| 02f place the robot | scene frame transform, quaternion, initial actuator values | robot entity and `initial_state_digest` | none; held in the load result |
| 02g bind and report | the whole assembly | `ResidentialLoadResult` | `load-report.json` from the load invocation |

## Invariants

- **One semantic inventory.** The semantic ids in the manifest, the OpenUSD
  stage sidecar, and the loaded runtime mapping are the same set in the same
  order, and every geometry prim has exactly one owning semantic id.
- **One ground authority.** A scene has exactly one terrain height map, and
  exactly one native terrain entity is created from it. Road, footpath, verge,
  lot, drive, path, lawn, and garden are regions of that map, never a second
  ground body. The scene object declares its terrain-region membership, and the
  exporter, the physics builder, the loader, and the validator read that
  declaration, so no two builders can alias a different set.
- **Hashes bind the scene.** Every file among the scene artifacts is referenced
  by location and exact content hash, and the resolved-stage inventory digest is
  independent of incidental serialisation metadata. The hash is checked at
  each handover — to another process, another machine, another run, or another
  time — once: inside one process the parsed data is the identity
  ([general ADR 04](../../general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail)).
- **The OpenUSD stage is self-contained.** The exported OpenUSD stage authors
  its geometry and materials inline and references no file outside itself, so
  its own bytes are the whole render input. Imported assets are attached
  through the specification's prepared entries, which the asset-store lock
  manifest pins.
- **Validation precedes the backend.** No backend may start, and no scene file
  may be rewritten, before `EnvironmentFactoryValidation.accepted` is true.
- **Roles survive the edge.** An interaction role is never changed by export or
  loading. `KINEMATIC_VISUAL` content stays non-colliding, and content inside
  the task interaction region stays collidable, or the load is refused.
- **The spawn is read, never chosen.** Loading uses the manifest's default spawn
  candidate and fails on any other id; it never searches for a workable pose.
- **The mapping is computed once.** The runtime mapping digest is computed when
  the scene is loaded, and every later report reuses it rather than hashing the
  binding list again.
- **Simulation time starts at reset.** Loading produces a scene in its declared
  initial runtime state snapshot with zero velocities; the first step is the
  first advance of simulation time.
