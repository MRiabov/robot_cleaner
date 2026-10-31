# Assembly testing

What proves the scene assembly stage: one seed producing one scene, a condition
counted only when the compiled geometry supports it, and a corpus of distinct
scenes. Unit tests live beside the code.

Entry points: `scripts/environment/generate_neutral_corpus.py` and
`scripts/environment/prepare_residential_source.py`.

## Integration

### A seed and a profile produce one ordered scene and one semantic inventory

#### Setup

A checked-in profile id and one seed, with the generator revision and asset
catalogue revision the run will keep.

#### Exercise

Generate the scene twice and compare the two manifests byte for byte.

#### Verify

`tests/environment_generation/test_procedural_environment.py::test_same_seed_and_profile_produce_identical_ordered_scene_manifest`
— the ordered scene object list, the semantic ids, the terrain samples, the job
specification, and the generation decisions agree, and `SceneValidator` reports
no reason.

#### Fail

A scene whose scene object order or semantic ids change between two runs of one
seed fails, because every later file in the scene artifacts names scene objects
by that order and those ids.

### A claimed scene condition is accepted only when the compiled scene proves it

#### Setup

A capability manifest, a scene, and a requested condition tag with no matching
geometry.

#### Exercise

Qualify the scene against the manifest's predicate for that condition, then
remove the compiled scene objects that satisfy it and qualify again.

#### Verify

`tests/environment_generation/test_environment_capability_manifest.py::test_removing_compiled_scene_evidence_fails_even_when_the_requested_tag_remains`
and
`tests/environment_generation/test_procedural_environment.py::test_visual_context_inside_task_envelope_is_rejected_with_stable_reason`
— a requested tag alone never passes, and a visual-only scene object inside the
task interaction region is refused with `VISUAL_ROLE_INTERSECTION`.

#### Fail

A condition that passes on the tag alone fails this test, which is the point:
the generator's request is an index key, not a measurement.

### The generated ground is one height map

#### Setup

A fixed profile with a raised house pad and a connected drive, and the seven
fixed terrain cases.

#### Exercise

Sample the compiled height field along the access route, at the foundation
corners, and on the road, drive, lawn, and gravel regions.

#### Verify

`tests/environment_generation/test_procedural_environment.py::test_ground_is_continuous_and_the_drive_connects_to_the_house_entry`
and
`tests/environment_generation/test_procedural_environment.py::test_o1_fixed_terrain_cases_change_real_height_field_samples`
— the scene carries one terrain height map named `terrain.site.heightfield`, the
drive meets the entry on it, and each terrain case changes real samples rather
than a label.

#### Fail

A scene that adds a ground plane, a per-region ground body, or a flat slab above
the height map fails, because two ground authorities make ground contact
ambiguous.

### The synthesis corpus preregisters one thousand unique seeds

#### Setup

The checked-in plan `config/procedural-environments/m8-synthesis-plan-v1.json`
and the structural signature revision it keeps.

#### Exercise

`scripts/environment/generate_neutral_corpus.py` writes the pinned scenes in
plan order, and the structural signature is recomputed for each one.

#### Verify

`tests/environment_generation/test_synthesis_corpus.py` — the plan holds exactly
1,000 unique seeds in order with the declared per-quota minima, a written corpus
keeps plan order and yields one unique manifest and one unique structural
signature per scene, and a generation failure is retained without retry or
replacement.

#### Fail

A corpus that retries a failed seed, replaces a scene, or counts two scenes
whose signatures differ only in identifiers, colour, or sub-threshold coordinate
jitter fails. Generating, loading, and reviewing all 1,000 scenes is a scheduled
policy qualification run; it is not part of the ordinary test tier.
