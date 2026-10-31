# Front garden testing

The end-to-end and integration tests for the front garden. Unit tests live
beside the code.

## E2E

### A nominal front access reaches two approaches (`ENV-002`)

#### Setup

A fixed seed with a supported frontage, rendered through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render robot-cleaner \
  --logs-dir artifacts/milestone-8/o5-front-garden-access \
  render-m8-o5-front-garden-access --seed 0 \
  --profile dublin-raised-basement-terrace \
  --output-dir artifacts/milestone-8/o5-front-garden-access
```

#### Exercise

Read the access plan, the spawn candidates, the routes, and the access
close-ups.

#### Verify

One default spawn is qualified, the route starts at that spawn, visits two
approach poses, ends at a safe pose inside the region, and the render shows the
same path, steps, and panels.

#### Fail

A route that starts outside the region, skips an approach, or ends outside the
safe pose fails the check.

### The frontage family is not re-rolled

#### Setup

A raised Dublin terrace profile and a wide Tralee frontage profile at one seed.

#### Exercise

Compile both and compare their edge members, opening arrangement, and access.

#### Verify

The Dublin job site keeps no in-lot driveway, low plinths, iron railings, and a
low open pedestrian panel; the Tralee job site keeps a driveway between rendered
walls and piers with paired panels.

#### Fail

A driveway appearing on the Dublin profile, or a missing drive on the Tralee
profile, fails the check.

## Integration

### A driveway always has two complete panels

#### Setup

A topology with `drive_variant = SINGLE` and a vehicle-sized drive.

#### Exercise

Compile the frontage through
`tests/environment_generation/test_front_garden_access.py`.

#### Verify

Two independently hinged vehicle panels span the opening, the clearance each
side of the vehicle is at least `0.20 m`, and the panels and the edge members
share one plane.

#### Fail

One panel, a panel short of the opening, or a vehicle with less clearance fails
the check.

### A narrowed passage still closes

#### Setup

A route variant that narrows the side passage.

#### Exercise

Compile the side panel and its infill at the narrowed width.

#### Verify

The panel plus fixed infill spans the physical passage, the moving assembly
rotates together, and no unmodelled strip remains.

#### Fail

A freestanding panel or an open strip fails the check.
