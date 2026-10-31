# Backyard testing

The end-to-end and integration tests for the backyard. Unit tests live beside
the code.

## E2E

### Every named rear family exists and is supported (`ENV-005`)

#### Setup

A fixed seed with a supported rear territory, rendered through:

```bash
PYOPENGL_PLATFORM=egl uv run --locked --extra sim --extra render robot-cleaner \
  --logs-dir artifacts/milestone-8/o6-backyard-access \
  render-m8-o6-backyard-access --seed 2 \
  --profile dublin-raised-basement-terrace \
  --output-dir artifacts/milestone-8/o6-backyard-access
```

#### Exercise

Read the rear objects, their owners and supports, the side-access and backyard
cameras, and the access plan.

#### Verify

Each named rear family is present where the profile calls for it, every scene
object names an owner and a support, and the render shows the same assemblies.

#### Fail

A rear scene object without a support, or a named family missing from a profile
that requires it, fails the check.

### Rear work leaves the job when the route cannot exist

#### Setup

A topology with no structural rear access, and one with a blocked passage.

#### Exercise

Generate the job specification and the access plan.

#### Verify

The rear panes keep their identity and are not required targets, and the blocked
route reports its stable reason.

#### Fail

A required rear target behind a blocked route fails the check.

## Integration

### The landing meets the rear door and the deck follows it

#### Setup

A supported rear territory with a rear door and a seeded deck.

#### Exercise

Compile the scene through
`tests/environment_generation/test_backyard_access.py`.

#### Verify

The landing bridges the threshold to the deck, the deck is centred on the
landing, and the rear lot edge closes the garden behind it.

#### Fail

A rear door that opens onto lawn, or a deck offset from its landing, fails the
check.

### A narrow passage writes its recovery reason

#### Setup

Two seeded side passages with different widths.

#### Exercise

Compile the access truth and compare the routes.

#### Verify

The narrow case reports `REVERSE_ONLY`, `NO_TURNAROUND`, or a blocked reason,
and the wide case reports an executable forward route.

#### Fail

A narrow passage advertised as nominal forward access fails the check.
