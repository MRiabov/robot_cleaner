# Glazing testing

The end-to-end and integration tests for glazing. Unit tests live beside the
code.

## E2E

### Every supported form keeps exact pane geometry (`ENV-010`)

#### Setup

The fixed seeds that carry shaped, projected, and multi-plane glazing, rendered
through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render robot-cleaner \
  --logs-dir artifacts/milestone-8/o4-complex-glazing \
  render-m8-o4-complex-glazing --seed 101 \
  --profile tralee-multi-glazed-bungalow \
  --output-dir artifacts/milestone-8/o4-complex-glazing
```

#### Exercise

Read the pane surfaces and the cleaning-head close-ups for each form.

#### Verify

Each supported shape, subdivision, and projection keeps its own outline,
transform, and normal, and the render shows the same assembly.

#### Fail

A shaped pane reported as a rectangle that contains it fails the check.

### An open section is visible and outside the target set

#### Setup

Seed `801` at profile `dublin-operable-windows`, rendered through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render robot-cleaner \
  --logs-dir artifacts/milestone-8/o4-operable-motion \
  render-m8-o4-operable-motion --seed 801 \
  --profile dublin-operable-windows \
  --output-dir artifacts/milestone-8/o4-operable-motion
```

#### Exercise

Read the motion frames and the job specification.

#### Verify

One pane id rotates or translates per section, the stays or balance channels
follow it, nothing crosses the fixed frame front plane, and the assembly is
absent from the cleaning target set.

#### Fail

A closed pane left under an open section, or an open section still listed as a
target, fails the check.

## Integration

### A canted bay is contained and exact

#### Setup

A profile with a one-storey bay and one with a two-storey bay.

#### Exercise

Compile both through `tests/environment_generation/test_complex_glazing.py`.

#### Verify

Three faces exist per storey, return walls and side panes are at `45` degrees,
the bay stays inside the front elevation with its corner reveal, the cap is
flat, the base is grounded, and no backing window remains.

#### Fail

A bay crossing the house corner, a rectangular cap, or a redundant pane inside
the projection fails the check.

### A decorative bar does not become an obstacle

#### Setup

A fixed picture window with between-glass bars.

#### Exercise

Compile the bars and render the semantic and collision passes.

#### Verify

The bars carry stable ids, are visual-only, and the pane remains one cleanable
region.

#### Fail

A visible bar listed as a collision member or as a pane outline fails the
check.
