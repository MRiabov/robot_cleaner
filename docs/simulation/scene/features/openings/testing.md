# Openings testing

The end-to-end and integration tests for openings. Unit tests live beside the
code.

## E2E

### Every cleanable pane has exact geometry (`ENV-001`)

#### Setup

A fixed seed with a nominal integrated house, exported to an OpenUSD stage.

#### Exercise

Compile the pane surfaces, then render the eye-level window close-ups through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render robot-cleaner \
  --logs-dir artifacts/milestone-8/o3-doors-windows \
  render-m8-o3-doors-windows --seed 701 \
  --profile dublin-zero-setback-bay \
  --output-dir artifacts/milestone-8/o3-doors-windows
```

#### Verify

Each pane has one outline, one job site transform, a unit normal, and an
approach vector parallel to it; panes and members close the clear opening; the
render shows the same frames, reveals, and sills.

#### Fail

A pane without a pane surface, a reversed approach, or a pane sitting in solid
wall fails the check.

### The nominal house exposes two windows and four panes

#### Setup

The nominal profile at its fixed seed.

#### Exercise

Read the job specification and the pane surfaces.

#### Verify

At least two windows and four cleanable panes are targets, chosen from pane
geometry rather than from a reachability flag.

#### Fail

A target set built from tags, or fewer than four cleanable panes, fails the
check.

## Integration

### An unequal vertical split stays off centre

#### Setup

An ordinary left and right window pair.

#### Exercise

Compile each frame graph through `rectangular_window_grid`.

#### Verify

One full-height wide cell and one narrow cell exist per opening in `68/32`, the
mullion is off centre, and the narrow side mirrors across the pair.

#### Fail

An equal two-cell split fails the check.

### Glazed doors keep their sightline

#### Setup

The entrance, rear, and side doors plus a glazed rear extension.

#### Exercise

Compile the panel profiles through
`tests/environment_generation/test_door_profiles.py`.

#### Verify

The three reviewed profiles exist, and no solid part overlaps a glazing
rectangle in the panel plane.

#### Fail

An opaque member coplanar with the glazing fails the check.
