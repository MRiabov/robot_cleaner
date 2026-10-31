# Scene assembly stage

Turning a seed and a generation profile into one validated scene, and publishing
it as checked scene artifacts.

## Purpose

This step is the only one that invents a scene. It samples the job site, builds
the content, validates the result, qualifies the robot spawn against the final
ground, and writes the five files that every later step reads. After assembly
the scene is fixed: no later step may change its geometry, its semantic ids, or
its spawn.

## Trigger

A caller wants one scene: a seed, a `ResidentialGenerationProfile`, and an
optional frontage grade. The explicit seed is the trigger for every ordinary
run; a run that needs a different scene changes the seed, not the generator.

## Pre

- The generator revision and the asset catalogue revision are known, because
  both are recorded in the manifest and both change the geometry.
- A checked-in profile exists, or the caller supplies one: `profile_id`,
  building forms, required and optional features, a bounded optional-feature
  count, difficulty, and an optional source reference.
- The asset catalogue resolves. An imported family that is not in the locked
  closure is a refusal, not an omission.

## Reads

- The checked-in profiles in
  `src/robot_cleaner/simulation/scene/infrastructure/construction/profiles.py`,
  and any external profile such as
  `config/procedural-environments/suburban-mixed-v1.json`.
- The scene content grammar and its capability manifest.

## Must not

- Import a simulator API, or produce anything that names a simulator index. The
  scene is simulator-neutral data, and the backend that consumes it lives behind
  the scene loading stage.
- Export an OpenUSD stage from a scene that has not passed validation, or hand
  edit an exported OpenUSD stage.
- Choose a spawn before the final terrain and terrain-mounted geometry are
  compiled, or silently relocate a spawn that no longer qualifies.
- Repair an invalid scene on the way out, or drop a scene object to make the
  scene pass.

## Do

`ResidentialSceneGenerator.generate` in
`src/robot_cleaner/simulation/scene/infrastructure/assembly/generation.py`
returns one `ResidentialSceneSpec`. It samples the settlement family, lot,
topology, frontage grade, terrain case, house form, openings, garden, access,
vegetation, clutter, and neighbourhood context from the seed, records every
decision in `generation_decisions`, and qualifies the default spawn against the
support field it has just compiled.

`SceneValidator.validate`, in `scene/infrastructure/validation/`, then returns a
`SceneValidationReport`: an empty reason set, or a `SceneValidationReason` per
failure with the semantic ids and numeric values involved.

`write_development_residential_source` in
`src/robot_cleaner/simulation/infrastructure/openusd/residential_source.py`
writes the neutral manifest, exports the self-contained OpenUSD stage and its
sidecar through `export_o6_backyard_access_stage`, and assembles the
`EnvironmentArtifactBundle` and `EnvironmentRevisionBundle` that name every file
by exact hash. `write_residential_registration_manifest` in
`src/robot_cleaner/simulation/scene/infrastructure/registration_source.py`
writes the scene registration that loading reads: which files, their exact
hashes, and the revision set. It does not copy the spawn list, which lives in
the manifest's access plan.

## Persist

| Stored file | Format | Written by |
| --- | --- | --- |
| `residential-scene.json` | the `ResidentialSceneSpec` as JSON | `write_development_residential_source` |
| `o6-backyard-access.usda` | OpenUSD stage | `export_o6_backyard_access_stage` |
| `o6-backyard-access.sidecar.json` | `UsdStageSidecar` | `export_o6_backyard_access_stage` |
| `environment-registration.json` | the scene registration: files, exact hashes, and revisions | `write_residential_registration_manifest` |

Every file among the scene artifacts is written once and never edited
afterwards. A change to the scene produces a new directory, not a new version
of a file in the old one.

## Fail

- A duplicate or missing semantic id, a missing parent, a pane outside its
  owning front or rear elevation, an invalid approach pose, or an incomplete
  pane partition stops assembly with the matching code, such as
  `DUPLICATE_IDENTIFIER`, `MISSING_PARENT`, `PANE_OUTSIDE_FACADE`, or
  `INCOMPLETE_PANE_PARTITION`.
- A polygon that does not enclose an area, a containment cycle, or a reference
  to a scene object that does not exist stops it with `INVALID_POLYGON`,
  `COMPOSITION_CYCLE`, or `MISSING_REFERENCE`.
- A floating scene object, an unintended intersection, a missing clearance, a
  scene object outside its lot, or an incoherent scene join stops it with
  `FLOATING_OBJECT`, `UNINTENDED_INTERSECTION`, `CLEARANCE_FAILURE`,
  `LOT_CONTEXT_ESCAPE`, or `INCOHERENT_JOIN`.
- A visual-only scene object that intersects the task interaction region stops
  it with `VISUAL_ROLE_INTERSECTION`, because a collision the robot can reach
  would otherwise be invisible.
- A partial scene, an invalid garden placement, an invalid access plan, or an
  invalid vegetation assembly stops it with `INVALID_PARTIAL_SCENE`,
  `INVALID_GARDEN_PLACEMENT`, `INVALID_ACCESS_PLAN`, or
  `INVALID_VEGETATION_ASSEMBLY`.

The full set is `SceneValidationReason` in
`src/robot_cleaner/simulation/scene/infrastructure/validation/models.py`. A
failed assembly writes no scene artifacts.

## Out

The five stored scene artifacts above, the `EnvironmentArtifactBundle`, the
`EnvironmentRevisionBundle`, and the path where the registration is written.
Nothing in the output names a simulator entity, and nothing in it is a
measurement.

## Invariants

- One seed, profile, and revision set produce one scene, and the same ordered
  semantic id set, within the recorded numeric tolerances.
- Every geometry prim has exactly one owning semantic id, and prims are emitted
  in semantic id order.
- The scene has exactly one terrain height map and one declared ground
  footprint; every other ground region is a region of it.
- The spawn is chosen after the terrain, is qualified against the reset-state
  robot, and is recorded once.
- The OpenUSD stage is generated output. It is never read back as the source of
  truth, and it is never edited by hand.
