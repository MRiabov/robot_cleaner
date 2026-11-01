# Terrain testing

The end-to-end and integration tests for terrain. Unit tests live beside the
code: `tests/general/simulation/test_residential_terrain_kernel.py` compares the
vectorised lattice against the scalar contract for every cell.

## E2E

### A scene loads on one terrain height map (`ENV-013`)

#### Setup

A fixed seed and a profile with a non-zero frontage grade. The manifest is
written by `scripts/environment/generate_neutral_corpus.py` and carries the
digest of its `HeightFieldTerrain`.

#### Exercise

The legacy final-scene render entry point was deleted with its backend, so this
case has no runnable entry point yet. Build the scene through
`ResidentialSceneGenerator` and the MuJoCo scene builder, count the ground
entities the backend created, and read the realised road and house-pad heights
back from the loaded scene.

#### Verify

The manifest holds one height-map digest, the backend holds one ground entity
spanning the declared footprint, and the realised datums match the recorded ones
within the recorded tolerance.

#### Fail

A second ground entity, a ground plane, or a support box fails the same check
with the extra entity named.

#### Mocked

None. The renderer and the backend are real.

### A failed unit stays in the corpus at its ordinal (`ENV-012`)

#### Setup

A plan whose entry at one ordinal points at a profile and seed that cannot be
generated.

#### Exercise

Run `scripts/environment/generate_neutral_corpus.py` over the plan prefix.

#### Verify

`tests/environment_generation/test_synthesis_corpus.py` stores the failure at
that ordinal with the reason and leaves the rest of the prefix untouched.

#### Fail

A retry, a replacement seed, or a silently shorter report fails the check.

## Integration

### The frontage grade reaches the compiled objects

#### Setup

Two manifests that differ only in requested grade.

#### Exercise

Compile both scenes through `ResidentialSceneGenerator`.

#### Verify

The transition type, the realised rise, and the entrance and step geometry
change together, and unrelated structure keeps the same bounds.

#### Fail

A steep request that compiles to one stretched ramp fails the check.

### The height map carries the frontage ground

#### Setup

The draw that showed the fault (seed `1944685605` with
`tralee-multi-glazed-bungalow`) and three other seeds with a non-zero requested
grade. The test is
`tests/environment_generation/simulation/scene/infrastructure/test_procedural_environment.py::test_graded_height_map_carries_the_house_pad_and_never_buries_it`.

#### Exercise

Generate each scene through `ResidentialSceneGenerator` and read the height map
at the four plan corners of the foundation support (`house.foundation.plinth`,
or `house.main` on a ground-floor form).

#### Verify

The four samples are one level pad and each equals the foundation's underside
within `0.01 m`, so no corner floats above the map or sits below it.

#### Fail

A corner more than `0.01 m` above or below the foundation, or a pad whose
corners differ by more than `0.01 m`, fails the check.

#### Mocked

None. The generator and the height map are real.

### Fence panels and vegetation sit on the sampled ground

#### Setup

The same reported draw. The tests are
`tests/environment_generation/simulation/scene/infrastructure/test_procedural_environment.py::test_boundary_fence_follows_the_sampled_ground`
and
`…::test_vegetation_is_grounded_and_the_context_tree_is_outside_the_neighbour_shell`.

#### Exercise

Generate the scene and read the height map under every rear-fence panel end and
under each tree trunk.

#### Verify

Each fence panel's underside slope and centre equal the sampled ground under
its ends within `0.02 m` and `0.5` degrees; each trunk's base equals the ground
under it within `0.05 m`; the neighbouring context tree does not overlap the
neighbour house footprint.

#### Fail

A level panel over sloping ground, a trunk base above or below the map by more
than the tolerance, or a context tree inside a house fails the check.

#### Mocked

None. The generator and the height map are real.

### A duplicate support body is refused

#### Setup

A valid scene with a drive.

#### Exercise

Add a supporting box under the drive, or a second terrain scene object.

#### Verify

`SceneValidator` refuses the scene with `UNSUPPORTED_OBJECT` or
`UNINTENDED_INTERSECTION` and names both bodies.

#### Fail

A scene that validates with two support bodies fails the check.
