# Imported assets testing

The end-to-end and integration tests for imported assets. Unit tests live beside
the code.

## E2E

### The exact prepared asset is the one that loads (`ENV-010`)

#### Setup

The accepted 13-family selection and its lock manifest, fetched into an ignored
data directory.

#### Exercise

Compose an integrated OpenUSD stage through
`tests/environment_generation/test_distributed_asset_catalog.py` and render it
through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render \
  python scripts/assets/render_distributed_asset_catalog.py <asset-manifest> \
  --output-dir artifacts/milestone-8/o8-imported-development
```

#### Verify

Every OpenUSD stage reference, catalog entry, and prepared GLB hash agree, the
render shows the prepared meshes rather than boxes, and each family stays under
its triangle and texture ceiling.

#### Fail

A placeholder box, a substituted mesh, or an over-budget family fails the check.

### A development fixture cannot enter an accepted scene

#### Setup

A lock manifest that still holds the project-authored fixtures.

#### Exercise

Resolve the catalog under an accepted profile.

#### Verify

The run refuses with a stable reason naming the family, and only the review
profile reports itself eligible.

#### Fail

An accepted scene that selects a project-authored fixture fails the check.

## Integration

### A changed source or channel is refused

#### Setup

A prepared catalog and its recorded pins.

#### Exercise

Change the source hash or a texture channel pin.

#### Verify

Preparation refuses before producing a catalog and names the mismatched entry.

#### Fail

A catalog written from unverified bytes fails the check.

### A dynamic asset starts clear of its support

#### Setup

A loose asset classified as `DYNAMIC_RIGID` and a static collider.

#### Exercise

Compose both into a Genesis scene.

#### Verify

The loose asset starts above its support by the greater of `0.005 m` or one
percent of its height, the static collider keeps zero clearance, and the neutral
placement is unchanged.

#### Fail

A dynamic asset interpenetrating its support, or a lifted static collider, fails
the check.
