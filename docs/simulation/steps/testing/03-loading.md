# Loading testing

What proves the scene loading stage: one build, one terrain, one robot, a
binding for every semantic id, and a run that starts from a settled reset. Unit
tests live beside the code.

The load itself is exercised today through the recipes under
`scripts/environment/`; the test module is planned and will live at
`tests/environment_generation/test_residential_load.py`, because it builds a
real scene and therefore belongs to the environment-generation tier.

## E2E

### An admitted scene loads once with one terrain, one robot, and a complete mapping

#### Setup

The admitted O5/O6 development source and its qualified default spawn.

#### Exercise

`scripts/environment/load_residential_source.py` loads the scene and writes its
report.

#### Verify

Planned at `tests/environment_generation/test_residential_load.py`: one scene
build, exactly one `terrain.site.heightfield` entity, exactly one static
collision aggregate, one articulated robot at the admitted spawn, one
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

## Integration

### A visual-only preview renders the admitted scene without rigid bodies

#### Setup

An admitted residential source and the canonical camera list.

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
