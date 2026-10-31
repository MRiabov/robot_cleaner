# Vegetation testing

The end-to-end and integration tests for vegetation. Unit tests live beside the
code.

## E2E

### Tree members are distinct, grounded, and task-relevant (`ENV-001`)

#### Setup

A fixed seed with a mature front tree and a rear tree, rendered through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render robot-cleaner \
  --logs-dir artifacts/milestone-8/o7-vegetation \
  render-m8-o7-vegetation \
  --asset-root artifacts/milestone-8/o7-imported-vegetation-catalog \
  --output-dir artifacts/milestone-8/o7-vegetation --include-tree-model
```

#### Exercise

Read the tree members, their bounds, their supports, and the compiled route.

#### Verify

Root, trunk, branch, and canopy members exist with separate ids, sit on their
owning support, and the declared root envelope changes the front route while
nominal access stays executable.

#### Fail

One undivided tree mesh, a floating trunk, or a root envelope that seals every
route fails the check.

### Distant planting is visual-only

#### Setup

A fixed seed with context planting outside every interaction envelope.

#### Exercise

Load the scene and inspect the runtime entity types and the collision passes.

#### Verify

The distant planting renders with stable ids and no collision, contact, or
constraint, while reachable planting stays collidable.

#### Fail

A reachable hedge marked visual-only, or a distant hedge carrying collision,
fails the check.

## Integration

### A hedge run keeps the side passage open

#### Setup

A job site with a side passage and a neighbour-edge hedge.

#### Exercise

Compile the hedge runs through
`tests/environment_generation/test_residential_vegetation.py`.

#### Verify

Two grounded runs follow the wall with a deliberate gap, at least `1.8 m` of
passage width stays clear, and the frontage hedge sits on the neighbour edge
rather than across the route.

#### Fail

A hedge closing the passage, or a hedge proxy with no owning wall, fails the
check.

### Imported foliage keeps the box as the collision authority

#### Setup

A reachable shrub and a clipped hedge.

#### Exercise

Compose the imported catalog through
`tests/environment_generation/test_vegetation_assets.py`.

#### Verify

Each foliage instance references a pinned prepared GLB as visual-only, and the
owning semantic instance still exports one collidable box.

#### Fail

A foliage mesh that collides, or a hedge with no collidable proxy, fails the
check.
