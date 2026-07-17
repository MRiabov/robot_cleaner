# M8 Canted Bay Windows

## Outcome

Model the shallow front projections visible on Irish residential references as
real canted bays: one broad centre window and two narrower windows on
45-degree return walls. Support both one-storey bays and full-height two-storey
bays through the residential profile rather than maintaining one decorative
box for every house.

The owner-supplied
[Victoria Road 13, Dublin reference](../../research/procedural-environments/dublin-residential-frontages/README.md#reference-14-victoria-road-13--repeating-canted-bay-terrace)
is the qualitative anchor for the one-storey form and records why this is a
reusable terrace morphology rather than a one-house exception.

## Geometry Contract

- The bay centre aligns with an existing lower front-facade aperture, which is
  the open-backed connection to the house.
- The front plane and both return planes have separate masonry bands, physical
  exterior frames and stable pane identities.
- Return-wall and pane yaw is exactly 45 degrees in magnitude.
- A one-storey bay contains three window faces; a two-storey bay repeats the
  three-face composition at the upper level for six panes total.
- The bay has a ground-supported base and a flat cap attached to its structural
  tree.
- Invalid zero-, over-height or above-house storey counts fail before scene
  materialization.

The implementation does not claim window articulation, cleaning reachability,
collision response, support stability or policy qualification.

## Verification And Visual Evidence

Focused deterministic coverage checks the three lower pane faces, exact
45-degree side-wall and side-pane yaw, exterior centre mullion, flat cap and
the six-pane two-storey variant.

Fast Kinematic Genesis review portfolios were generated with seed `701`:

- one storey: `dublin-zero-setback-bay` at
  `/tmp/m8-o4-canted-bay-one-storey-20260717`;
- two storeys: `tralee-car-occluded-hardstanding` at
  `/tmp/m8-o4-canted-bay-full-height-20260717`.

The implementer inspected the front and opposing oblique shaded views plus the
bay-closeup shaded, edge, semantic-ID and collision passes at original
960 x 720 resolution. Both variants are recognisable, attached and grounded;
all three faces are visible; the full-height form repeats the window stack; and
the diagnostic passes preserve separate members and runtime identities. The
aggregate-bounds review camera was widened after its first render cropped the
new full-height assembly.

These Kinematic previews prove visible geometry, transforms, composition,
camera framing and runtime identity only. Physics, contact, support, collision
behavior, cleaning access and policy behavior are `NOT_EVALUATED`. O3 and O4
remain unaccepted pending their owning acceptance reviews.
