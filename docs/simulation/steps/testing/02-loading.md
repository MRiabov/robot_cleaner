# Loading testing

What proves the scene loading stage: a scene that is not the one that was
registered is refused before a backend starts, and then one build, one terrain,
one robot, a binding for every semantic id, and a run that starts from a settled
reset. Unit tests live beside the code.

The load itself is exercised today through the recipes under
`scripts/environment/`; the test module is planned and will live at
`tests/environment_generation/test_residential_load.py`, because it builds a
real scene and therefore belongs to the environment-generation tier.

## Integration

### A changed file in the scene artifacts is refused before the backend starts

#### Setup

A registered residential source, then one changed file per case: the OpenUSD
stage, the asset closure, one closure member, the sidecar's inventory claim, and
the declared loader revision. The builder is a fake that fails if it is called.

#### Exercise

Validate the request with each mutation in turn.

#### Verify

`tests/general/simulation/test_environment_factory.py` — each case returns the
matching reason, such as `STAGE_ARTIFACT_MISMATCH`,
`ASSET_CLOSURE_MISMATCH`, `STAGE_INVENTORY_MISMATCH`, or
`LOADER_REVISION_MISMATCH`, and the builder is never called.

#### Fail

A mutation that still produces an accepted validation fails, because the scene
would then run as something other than what was registered.

### An unqualified spawn or an unsupported revision is refused structurally

#### Setup

A valid registration, an unknown spawn candidate id, and a revision set the
factory does not support.

#### Exercise

Validate each request.

#### Verify

`tests/general/simulation/test_environment_factory.py::test_unknown_spawn_and_incompatible_revisions_fail_structurally`
— the result is refused, carries `UNKNOWN_OR_INCOMPATIBLE_SPAWN` and
`UNSUPPORTED_REVISIONS`, and carries no resolved spawn.

#### Fail

A refusal that still exposes a spawn candidate id fails, because a caller would
read a spawn from a decision that said no.

### The residential source validates only its own exact files

#### Setup

The O5/O6 development source written by the preparation recipe.

#### Exercise

Derive the spawn registration from the neutral manifest, validate the exact
artifacts, then add a spawn candidate to the serialized registration and change
the manifest's revision and bytes.

#### Verify

`tests/environment_generation/test_residential_environment_source.py` — the
exact artifacts are accepted, and the added spawn, the revision disagreement,
and the changed bytes each fail with `SPAWN_SOURCE_MISMATCH`,
`UNSUPPORTED_REVISIONS`, or `NEUTRAL_MANIFEST_MISMATCH` before any loader runs.

### Validation imports no simulator or OpenUSD API

#### Setup

The factory module and the registration reader.

#### Exercise

Import both in a process with no simulator or `pxr` installed.

#### Verify

`tests/general/simulation/test_environment_factory.py::test_factory_import_does_not_load_pxr_or_genesis`
and
`tests/environment_generation/test_residential_environment_source.py::test_registration_loader_imports_without_pxr_or_genesis`
— both import cleanly, so validation can run before a backend exists and on a
machine that will never build one.

#### Fail

A factory module that needs `pxr` or a simulator to decide whether a scene may
load fails, because the decision has to be possible without either.

### A visual-only preview renders the validated scene without rigid bodies

#### Setup

A validated residential source and the canonical camera list.

#### Exercise

`scripts/environment/render_residential_preview.py` renders the preview views.

#### Verify

Planned at `tests/environment_generation/test_residential_load.py`: every
created entity is visual-only, no rigid entity exists, the one terrain still
exists, and every requested view writes an image with its digest.

#### Fail

A preview that needs a rigid entity, or a collision-enabled terrain, fails: the
preview is a look at the scene, not a physics claim, and it may not buy its
speed by changing the scene's roles.

## E2E

### A validated scene loads once with one terrain, one robot, and a complete mapping

#### Setup

The validated O5/O6 development source and its qualified default spawn.

#### Exercise

`scripts/environment/load_residential_source.py` loads the scene and writes its
report.

#### Verify

Planned at `tests/environment_generation/test_residential_load.py`: one scene
build, exactly one `terrain.site.heightfield` entity, exactly one static
collision aggregate, one articulated robot at the validated spawn, one
`ResidentialRuntimeBinding` per sidecar entry whose name and type match the
sidecar, the terrain and initial runtime state snapshot digests present as
64-character digests, and the runtime mapping digest equal to the value the
report carries.

#### Fail

A second build, an entity name that differs from its semantic id, or a mapping
that is missing or duplicated fails. A visual-only semantic id delivered as a
rigid entity fails with `LOAD_RUNTIME_ENTITY_KIND_MISMATCH:<semantic id>` and
the scene is destroyed before the result is returned.

#### Mocked

None. The check is only meaningful against a real scene build.

### A bounded controller run starts from a settled reset

#### Setup

A loaded scene, the declared initial joint positions, and a seed.

#### Exercise

`scripts/environment/smoke_residential_runtime.py` resets, measures the settle,
drives forward, stops, and moves the mast extension. When a reset fails,
`scripts/environment/ablate_residential_reset.py` re-runs the same source with
an explicit static subset to attribute it.

#### Verify

Planned at `tests/environment_generation/test_residential_load.py`: the reset
settles below `0.02 m/s` planar and `0.05 rad/s` angular, the drive produces
measured displacement, every wheel reports ground contact, the chassis reports
none, the stop leaves the wheel targets at zero, and the mast extension moves
through bounded steps rather than one assignment.

#### Fail

A reset that starts moving fails before any actuator command is dispatched, and
a scene whose measured motion disagrees with its declared initial runtime state
snapshot fails rather than being re-settled until it passes.
