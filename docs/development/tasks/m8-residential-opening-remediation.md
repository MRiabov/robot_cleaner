# M8 Residential Opening Remediation

## Outcome

Repair the O2 residential generator so every visible extension and adjoining
house volume has a plausible, explicit window-and-door composition in the
actual Genesis review scene.

## Scope

- replace the single hard-coded extension window with profile-driven,
  wall-local extension window and door specifications;
- validate windows and doors together for wall containment and overlap;
- materialize adjoining-house front and rear apertures under adjoining-house
  ownership and include them in the OpenUSD structural export;
- add regression coverage for ordinary, wide, and multiple-glazed extensions,
  stable validation failures, and runtime export; and
- regenerate and inspect the five-profile O2 Kinematic portfolio.

This remediation does not add O3 bay, porch, or decorative-window variation,
does not claim rigid-body or physics acceptance, and does not accept O2.

## Acceptance Scenarios

1. Ordinary extensions contain three windows and one glazed garden door.
2. Wide and multiple-glazed extensions contain five windows and one glazed
   garden door; `tralee-reference-10` visibly demonstrates this case.
3. A visible adjoining two-storey house contains four front windows, four rear
   windows, and an entrance door in Genesis exports.
4. Window and door rectangles that overlap or leave their wall fail before
   materialization with stable reason codes.
5. The five-profile render portfolio shows no blank affected facade, detached
   frame, occluded door, or aperture collision in the relevant shaded, edge,
   and semantic-ID views.

## Validation

- focused residential and structural tests;
- `just check`;
- `just file-size`;
- `just test-general`; and
- `just render-m8-o2-structural-forms \
  /tmp/m8-o2-v9-residential-openings-20260717`.

The rendered output remains local implementation evidence pending independent
review under the M8 delivery tracker.
