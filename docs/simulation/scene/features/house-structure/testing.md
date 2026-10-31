# House structure testing

The end-to-end and integration tests for house structure. Unit tests live beside
the code.

## E2E

### The house is grounded, closed, and open where declared (`ENV-013`)

#### Setup

A fixed seed for each of the four settlement forms.

#### Exercise

Generate and export each scene through
`tests/environment_generation/test_building_structure_stage.py`, then render the
front, rear, and oblique cameras with
`robot-cleaner render-m8-o2-house-structural` at seeds `201`–`205` for profiles
`dublin-reference-01`, `dublin-reference-04`, `dublin-reference-12`,
`tralee-reference-01`, and `tralee-reference-10`, and index them with
`robot-cleaner index-m8-o2-structural-forms`.

#### Verify

Walls sit on the foundation, the roof closes over its walls, gables are closed
triangles, the chimney clears its own roof plane, and every declared aperture is
a hole.

#### Fail

A wall behind an aperture, an open gable, a floating roof, or a chimney inside
its stack fails the check.

### Extension apertures are profile-driven and contained

#### Setup

An ordinary extension profile and a wide, multi-glazed one.

#### Exercise

Compile both and export their OpenUSD stages.

#### Verify

The ordinary extension carries three windows and one glazed garden door, the
wide one carries five and one, and every rectangle is inside its wall without
overlap.

#### Fail

One hard-coded extension window, or a door overlapping a window, fails the
check.

## Integration

### The settlement form changes physical geometry

#### Setup

Four profiles that name different settlement forms at one seed.

#### Exercise

Compile the scenes and compare bounds, party walls, storey count, and roof form.

#### Verify

The differences are geometric, and the finished-floor datum is shared with the
openings on every form.

#### Fail

Two forms that differ only in a recorded label fail the check.

### A displaced structural member is refused

#### Setup

A valid house.

#### Exercise

Move a roof off its walls, reverse an elevation band, or leave a member without
a parent.

#### Verify

`SceneValidator` or the aggregate compiler refuses the scene with the involved
ids and a stable reason.

#### Fail

A scene that validates with an unreachable or floating member fails the check.
