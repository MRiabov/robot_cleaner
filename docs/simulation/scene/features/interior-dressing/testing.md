# Interior dressing testing

The end-to-end and integration tests for interior dressing. Unit tests live
beside the code.

## E2E

### Transparent glazing reveals a bounded room (`ENV-010`)

#### Setup

A fixed multi-storey scene, rendered through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render robot-cleaner \
  --logs-dir artifacts/milestone-8/interior-background \
  render-m8-o2-house-structural --seed 202 \
  --profile dublin-raised-basement-terrace \
  --output-dir artifacts/milestone-8/interior-background
```

The render covers the front elevation, oblique, robot-height, and cleaning-head
cameras.

#### Exercise

Read the rendered panes and the interior members.

#### Verify

Each inspected pane shows a complete room volume with floor, ceiling, storey
separation, curtains, a lamp, and furniture; ordinary sightlines terminate
inside the house; the glass stays visibly transparent.

#### Fail

Sky, a neighbouring building, or the opposite elevation seen through an
ordinary window fails the check.

### Every interior member is kinematic and collision-free

#### Setup

The same scene, loaded with its runtime mapping.

#### Exercise

Read the runtime entity types and the collision passes.

#### Verify

Every interior member is a kinematic visual member with collision disabled, and
none appears in a collision pass.

#### Fail

An interior member loaded as a collidable or dynamic entity fails the check.

## Integration

### Dressing does not change the exterior job

#### Setup

Two manifests that differ only in seeded curtain, lamp, and interior-light
choices.

#### Exercise

Compile both and compare pane surfaces, routes, cleaning bases, target counts,
and expected outcomes.

#### Verify

The measured differences are visual only.

#### Fail

A changed target count or a changed route between the two fails the check.

### An invalid background is refused

#### Setup

A valid scene.

#### Exercise

Move a curtain into the glass, place a ceiling across an opening, leave an
ordinary sightline unclosed, or move a member into the task region.

#### Verify

Validation refuses the scene with a stable interior-background reason and names
the member.

#### Fail

A scene that ships with an unclosed ordinary sightline fails the check.
