# Step contracts

The named data models that cross the three edges of the scene build, and the
invariants each edge guarantees. This file is authoritative: a step document
that disagrees with it is wrong.

## Step contracts

| Step | Responsibility | Input data model | Output data model |
| --- | --- | --- | --- |
| 01 scene assembly stage | turn a seed and a generation profile into a validated scene and its checked scene artifacts | `ResidentialGenerationProfile`, a seed, an optional frontage grade | `ResidentialSceneSpec`, `UsdStageSidecar`, `AssetClosure`, `EnvironmentArtifactBundle`, `EnvironmentRevisionBundle` |
| 02 scene admission stage | verify the scene artifacts, the revisions, and the spawn before a backend starts | `EnvironmentFactoryRequest` | `EnvironmentFactoryValidation` |
| 03 scene loading stage | build the admitted scene and the robot, and return the semantic-to-runtime mapping | `EnvironmentFactoryRequest` and the resolved spawn candidate id | `ResidentialLoadResult`, `EnvironmentSession` |

The scene assembly stage has no single request data model: its input is the
seed, the `ResidentialGenerationProfile`, and the optional frontage grade that
`ResidentialSceneGenerator.generate` accepts. A request data model is not worth
coining until a caller needs to store one.

## Sub-step contracts

| Sub-step | Input | Output | Stored record |
| --- | --- | --- | --- |
| 01a generate | seed, `ResidentialGenerationProfile`, frontage grade | `ResidentialSceneSpec` | `residential-scene.json` |
| 01b validate | `ResidentialSceneSpec` | `SceneValidationReport` | none; a failure is returned, not written |
| 01c export | `ResidentialSceneSpec` | `UsdStageSidecar` | `o6-backyard-access.usda`, `o6-backyard-access.sidecar.json` |
| 01d close the assets | the prepared asset entries in the scene | `AssetClosure` | `asset-closure.json` |
| 01e register | scene artifacts and revisions | `EnvironmentArtifactBundle`, `EnvironmentRevisionBundle` | `environment-registration.json` |
| 02a hash the files | `EnvironmentArtifactBundle` | `EnvironmentFactoryRejection` for every missing or mismatched file | none |
| 02b check the sidecar and closure | resolved-stage inventory, sidecar, asset closure | `EnvironmentFactoryRejection` for every disagreement | none |
| 02c resolve the spawn | requested spawn candidate id or the recorded default | resolved spawn candidate id | none |
| 03a build the OpenUSD stage | OpenUSD stage, sidecar, seed | `ResidentialRuntimeBinding` per semantic id | none; held in the load result |
| 03b build the terrain | the scene's one terrain height map | terrain entity and `terrain_heightmap_digest` | none; held in the load result |
| 03c place the robot | scene frame transform, quaternion, initial actuator values | robot entity and `initial_state_digest` | none; held in the load result |
| 03d bind and report | the whole assembly | `ResidentialLoadResult` | `load-report.json` from the load recipe |

## Invariants

- **One semantic inventory.** The semantic ids in the manifest, the OpenUSD
  stage sidecar, and the loaded runtime mapping are the same set in the same
  order, and every geometry prim has exactly one owning semantic id.
- **One ground authority.** A scene has exactly one terrain height map, and
  exactly one native terrain entity is created from it. Road, footpath, verge,
  lot, drive, path, lawn, and garden are regions of that map, never a second
  ground body.
- **Hashes bind the scene.** Every file in the scene artifacts is referenced by
  location and exact content hash, and the resolved-stage inventory digest is
  independent of incidental serialisation metadata.
- **Admission precedes the backend.** No backend may start, and no scene file
  may be rewritten, before `EnvironmentFactoryValidation.accepted` is true.
- **Roles survive the edge.** An interaction role is never changed by export or
  loading. `KINEMATIC_VISUAL` content stays non-colliding, and content inside
  the task interaction region stays collidable, or the load is refused.
- **The spawn is read, never chosen.** Loading uses the admitted or recorded
  default spawn candidate and fails on any other id; it never searches for a
  workable pose.
- **The mapping is computed once.** The runtime mapping digest is computed when
  the scene is loaded, and every later report reuses it rather than hashing the
  binding list again.
- **Simulation time starts at reset.** Loading produces a scene in its declared
  initial runtime state snapshot with zero velocities; the first step is the
  first advance of simulation time.
