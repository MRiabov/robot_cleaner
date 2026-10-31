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

Build the scene through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render \
  python scripts/qualification/render_final_scene.py --seed 811 \
  --profile dublin-street-close --frontage-grade-deg 3 \
  --output-dir artifacts/milestone-8/final-scene
```

Then count the ground entities the backend created and read the realised road
and house-pad heights back from the loaded scene.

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
