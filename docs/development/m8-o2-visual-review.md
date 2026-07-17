# M8 O2 Structural-House Review

Status: implementation evidence only. O2 remains unaccepted until this branch
is merged and a fresh reviewer independently inspects the current artifacts and
records a criterion-by-criterion verdict in the delivery tracker.

## Current Implementation Portfolio

The canonical visual portfolio is retained at
`artifacts/milestone-8/o2-implementation-v2-20260717/structural-forms` in the
feature worktree. It contains five fixed forms:

- `dublin-reference-01`, scene digest `e432d64c...`;
- `dublin-reference-04`, scene digest `5a504358...`;
- `dublin-reference-12`, scene digest `44084348...`;
- `tralee-reference-01`, scene digest `efcff081...`; and
- `tralee-reference-10`, scene digest `c4654337...`.

Each case contains 14 actual Genesis camera views at 960 x 720, shaded,
semantic-ID, normal, edge, and world-bounds passes, the canonical overview,
and 71 matching image digests. Every manifest also serializes the exact
compiled AABB for every sidecar-exported entity. The digest-validated portfolio
index was produced by:

```bash
just render-m8-o2-structural-forms \
  artifacts/milestone-8/o2-implementation-v2-20260717/structural-forms
```

The separate full rigid review is retained under
`artifacts/milestone-8/o2-implementation-v2-20260717/rigid-collision/dublin-reference-01`.
It binds 252 collidable structural/site members to actual Genesis
`RigidEntity` objects, leaves only declared visual context Kinematic, renders
all 14 canonical collision views, and has the same `e432d64c...` scene digest
as its visual pair. It completed in 33.08 seconds with 1,281,944 KiB peak RSS.
The aggregate digest over 393 retained PNG, JSON, and USDA files is
`8d200fc7fb090167b0c2d1640b3f29114fb3b2e8156ea7a21d5d4776977c7f6e`.

## Implementer Inspection

The implementer opened all five original-resolution overview/oblique forms,
the robot-height and rear-extension views for every form, representative roof
and drainage close-ups for gable, hip, and flat roofs, and original-resolution
edge, normal, world-bounds, and rigid-collision diagnostics.

Observed implementation result:

- terrace, semi-detached, hip-roof, flat-roof, and bungalow silhouettes are
  distinct and recognisable;
- front/rear apertures are visible as actual framed openings rather than
  painted rectangles on solid walls;
- main and extension roofs cover their owning footprints, extensions meet the
  rear wall, and named gutters/downpipes follow their roof/facade edges;
- the corrected bounds overlay leads with foundation, main shell, roof,
  gables, drainage, and extension joins, while the manifest retains every AABB;
- the rigid review preserves the same structural silhouette and reports real
  runtime entity types; its diagnostic yellow material is not used to judge
  surface quality; and
- no new crack, detached roof, floating extension, missing facade, or
  unexplained structural overlap was found in the inspected views.

Robot-height views intentionally expose occluders and raised-access geometry
from the robot's actual scale. They are not presentation renders and are judged
together with unobstructed front, rear, oblique, and close-up views.

## Machine Evidence

The exporter now fails before USD/Genesis materialization with stable reasons
for displaced foundation support, discontinuous roof coverage, detached rear
extensions, uncovered extension roofs, and displaced drainage. Controlled
comparisons hold seed/profile/grade constant while independently changing lot
width, lot depth, setback, corner condition, and placement. House form is
compared at a fixed profile and seed and changes actual party-wall versus
detached-wall structure.

The CPU Genesis build cannot use `Scene.render_all_cameras`: Genesis rejects
its `BatchRenderer` without CUDA. Qualification therefore retains the complete
14-view 960 x 720 path, while the CI smoke selection renders seven
representative views at 480 x 360. This reduced the isolated test from 30.46
seconds to 20.60 seconds without changing qualification artifacts.

Focused passing checks at this implementation revision include:

- `tests/general/test_building_structure_stage.py` and
  `tests/general/test_cli_o2_review.py`: 27 passed;
- the isolated O2 visual Genesis smoke: 1 passed in 20.79 seconds; and
- the complete visual portfolio index and full rigid collision materialization
  described above.

Render success, this implementer review, and valid manifests do not accept O2.

