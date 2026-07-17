# M8 O2 Structural-House Review

Status: accepted O2 evidence. The product owner accepted the corrected current
structural implementation as-is on 2026-07-17. The acceptance is recorded
criterion-by-criterion in the delivery tracker and is limited to O2 scope.

The `implementation-v4` portfolio below is historical evidence only. A later
integrated inspection found that the profile-specific corner road used a fixed
placement and could intersect or crowd sampled houses, and that it remained a
legacy raised box after the common road/drive terrain remediation. The
topology-derived, terrain-bound correction is documented in the
[O1 visual review](m8-o1-visual-review.md#corner-road-follow-up) and advances the
integrated review contract to `m8-o2-runtime-review-v6`. O2 requires a fresh
portfolio after that correction; none of the artifacts below may be used for
acceptance.

A post-merge `m8-o2-runtime-review-v6` implementation portfolio was generated
at `/tmp/m8-o2-post-road-merge-20260717-1208` and all 70 required shaded views
were inspected at original resolution. The corrected corner roads no longer
crowd the houses. The review still failed: the Dublin-04 reference side drive
remained a raised profile-specific box, and rear-extension roofs in the
two-storey cases visually crowded the first-floor window sills. The side drive,
reference lawn, and reference gravel are now terrain-bound under
`m8-o2-runtime-review-v7`; this invalidates that portfolio. Extension clearance
was then corrected by deriving the extension-wall height from overlapping upper
rear sills, reserving the full roof/fascia assembly and 150 mm of visible
masonry clearance. Profiles without an overlapping upper rear window retain
the ordinary 3 m extension height, and impossible low-sill combinations fail
closed. That geometry change advances the review contract to
`m8-o2-runtime-review-v8`; it requires fresh Genesis evidence before O2 can be
reviewed for acceptance.

The complete v8 implementation portfolio was generated at
`/tmp/m8-o2-v8-extension-clearance-20260717-1231`. Its five manifests each
contain 71 artifact digests and the portfolio index validates all five fixed
seeds and scene-spec digests. A subsequent user review rejected that portfolio:
the large adjoining two-storey volume had no visible windows or doors, ordinary
extensions exposed only one side window, and `tralee-reference-10` exposed
only one extension window. The v8 render must not be used for acceptance.

The aperture-composition remediation advances the generator and integrated
review contract to `m8-o2-runtime-review-v9`. Extension windows and a glazed
garden door are now declared together as validated wall-local apertures rather
than adding one hard-coded side window after the extension walls are built.
Ordinary extensions contain three windows and one glazed door. Wide and
multiple-glazed extensions contain five windows and one glazed door. The
visible adjoining west house now contains four front windows, four rear
windows, and one entrance door, all owned by the adjoining-house structural
tree and included in the Genesis structural export.

The complete v9 implementation portfolio was generated at
`/tmp/m8-o2-v9-residential-openings-20260717`. The implementer inspected the
front, rear, extension close-up, and both oblique shaded views across all five
fixed profiles at original 960 x 720 resolution. The v9 portfolio visibly
contains the declared opening compositions, including five extension windows
and one door on `tralee-reference-10` and the adjoining-house apertures in both
Dublin paired-house profiles. Representative edge and semantic-ID passes were
also inspected to confirm distinct opening geometry and runtime ownership.
No aperture collision, detached frame, occluded door, or newly blank visible
facade was found. This is implementation evidence only: the portfolio remains
`PENDING_VISUAL_INSPECTION`, and the fast Kinematic tier leaves collision,
support, stability, and policy behavior `NOT_EVALUATED`.

That portfolio is now superseded. Review of its Tralee corner-lot foundation
close-up exposed tarmac passing through the house. A shadow-disabled
actual-Genesis reproduction retained the defect and traced it to the native
terrain material raster's missing vertical-origin conversion, not to road
bounds or cast shadow. The corrected raster maps Genesis's lower-left terrain
UV origin to the image's upper-left row origin and advances this review contract
to `m8-o2-runtime-review-v9`. Fresh affected views are required; no v8 shaded
or material observation remains current evidence.

The focused v9 implementation evidence is at
`/tmp/m8-o2-v9-terrain-uv-origin-20260717`. It contains actual Genesis
Kinematic shaded, edge, normal, semantic-ID, and exact-world-bounds passes for
the reported Tralee foundation/top views and Dublin north-east/top views. All
twenty outputs were opened at original `960 x 720` resolution. In Tralee, the
side road is confined to the far side of the green public-realm buffer and no
tarmac remains beneath the foundation; the grey entrance finish follows the
intended front approach. In Dublin, the side road is likewise separated at the
lot edge, the front drive remains on its declared approach, and the soil/lawn
regions no longer carry mirrored road colour. Edge and normal passes retain one
continuous terrain surface, while semantic-ID remains scene-entity evidence
only because all material regions intentionally alias the one native terrain.
This is visual-only implementation evidence; collision, support, stability,
and independent O1/O2 acceptance remain `NOT_EVALUATED` here.

## Product-Owner Acceptance

Verdict: `PASS` for O2 at corrected implementation head
`64cff1a3f5622c90a5bf461712da2b789b92e3ac`. On 2026-07-17 the product owner
explicitly accepted O1 and O2 as-is. The verdict considers the complete v8
five-form structural portfolio together with the focused v9 actual-Genesis
rerender of every view affected by the terrain material-origin correction. It
accepts the four settlement forms, apertured structural walls, roof and gable
closure, extension attachment and closure, drainage placement, controlled lot
and house variation, and coherent O1 foundation/lot bounds.

The focused v9 run remains visual-only evidence for the material correction;
it does not retroactively claim a new rigid or motion result. O2 acceptance
relies on the already recorded structural validation and prior complete
portfolio for unchanged structure. Detailed glass appearance, openable doors
or windows, projected glazing, vegetation, imported assets, neighbourhood
context, autonomous spawn/task behavior, and `M8-FINAL` remain unaccepted and
belong to O3-O9 or later gates.

### Raised-entry reference correction

Inspection of that portfolio found that `dublin-reference-12` had inherited a
random 16.2-degree frontage grade even though its source is the near-grade,
hedge-enclosed villa. The resulting generic terrain stairs were both visually
unsupported and attached to the wrong reference. Fixed source-reference
profiles now retain their observed level frontage by default; explicit signed
grade overrides remain available for isolated O1 capability tests.

The long raised entrance belongs to `dublin-reference-06`. Its
`raised-basement-terrace` shell declares three grounded physical levels:
lower-ground at 0.1 m, the principal entrance at 2.8 m, and the upper floor at
5.6 m. Doors and windows reference those levels through the ordinary facade
aperture compiler; the lower-ground window is no longer a reference-specific
panel over a solid 2.8 m foundation plinth.

A 3.0 m-wide, fourteen-riser masonry entrance extension connects site grade to
the principal door. Separate tread and riser slabs roof its grounded lower-room
volume, stepped brick cheek walls and paired graspable handrails protect the
flight, and a continuous aperture-aware east wall encloses the lower side door
with front/rear piers and a masonry header. The main east facade declares no
unsupported second entrance. The adjoining terrace consumes the same grounded
three-level stack, so it needs neither a raised-entry grounding exception nor
separate lower-ground wall patches.

The product owner accepted this grounded-level and enclosed-stair remediation
on 2026-07-17 after inspecting the corrected Genesis shaded, edge and semantic
views for seed 203. The accepted scene digest is `5ef1088a...`; the exact
reproduction command is:

```bash
PYTHONPATH=src PYOPENGL_PLATFORM=egl robot-cleaner \
  render-m8-o2-house-structural \
  --seed 203 \
  --profile dublin-reference-06 \
  --output-dir <output-dir>/dublin-reference-06
```

These changes advance the generator to `p0-residential-grammar-v6`; older
raised-entry renders remain historical evidence only. This acceptance is
narrowly an O2 morphology correction and does not accept later M8 batches or
constitute model-backed policy qualification.

## Current Implementation Portfolio

The superseded visual portfolio is retained at
`artifacts/milestone-8/o2-implementation-v4-20260717/structural-forms` in the
feature worktree. It contains five fixed forms:

- `dublin-reference-01`, scene digest `dbfdd392...`;
- `dublin-reference-04`, scene digest `f2c805e3...`;
- `dublin-reference-12`, scene digest `26284a6e...`;
- `tralee-reference-01`, scene digest `11216261...`; and
- `tralee-reference-10`, scene digest `49657bfc...`.

Each case contains 14 actual Genesis camera views at 960 x 720, shaded,
semantic-ID, normal, edge, and world-bounds passes, the canonical overview,
and 71 matching image digests. Every manifest also serializes the exact
compiled AABB for every sidecar-exported entity. The digest-validated portfolio
index was produced by:

```bash
just render-m8-o2-structural-forms \
  artifacts/milestone-8/o2-implementation-v4-20260717/structural-forms
```

The separate full rigid review is retained under
`artifacts/milestone-8/o2-implementation-v4-20260717/rigid-collision/dublin-reference-01`.
It binds 266 collidable structural/site members to actual Genesis
`RigidEntity` objects, renders all 14 canonical collision views, and has the
same `dbfdd392...` scene digest as its visual pair. The aggregate digest over
395 retained PNG, JSON, and USDA files is
`2d540c6097e22c8d8de2a65d09f762a9e1fc524ae46e70c3963ff4bc141b7909`.

The prior v2 evidence is rejected and must not be used for acceptance. Its
review scene used the planning terrain rather than the Genesis-materialized
height field, retained free-standing reference glazing proxies, and included
an underside camera occluded by terrain. V4 renders the materialized scene,
removes those proxies, and replaces that view with `rear-foundation-low`.

## Implementer Inspection

The implementer opened all 70 shaded views at original resolution before the
final camera correction, then reopened every affected robot-height and facade
close-up after regeneration. Representative original-resolution edge, normal,
semantic-ID, and world-bounds passes were inspected, as were all 14 rigid
collision views.

Observed implementation result:

- terrace, semi-detached, hip-roof, flat-roof, and bungalow silhouettes are
  distinct and recognisable;
- front/rear apertures are visible as actual framed openings rather than
  painted rectangles on solid walls;
- every facade aperture is authored as a 2D wall-local rectangle and validated
  for wall containment and pairwise non-overlap before its frame, reveal, and
  shallow pane layers are projected once into world coordinates;
- glazing sits behind both the masonry face and frame: frames are recessed
  60 mm from the facade edge, panes sit farther inward, side reveals bridge
  the facade to the frame, and projecting sills remain collidable cleaning
  obstacles rather than decorative overlays;
- the former independent `reference.extension.glazing.*` pane slabs are absent;
- all five foundation corner sets agree with the rendered terrain height field
  within 1 cm, including positive and negative lot translations;
- main and extension roofs cover their owning footprints, extensions meet the
  rear wall, and named gutters/downpipes follow their roof/facade edges;
- attached pitched volumes have front and rear gable-prism closures instead of
  open triangular ends, and rear flat extensions have four physical perimeter
  fascia members rather than a visually unbounded top slab;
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
Their camera height is now derived from terrain at the camera XY position;
facade close-ups derive their target height from the emitted aperture bounds.
This keeps the evidence usable on both translated two-storey forms and the
single-storey bungalow.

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

- 37 focused residential-profile, building-structure, OpenUSD export, and
  qualification-input tests;
- materialized terrain-datum, facade-camera, and terrain-aware robot-camera
  checks: 3 passed;
- `just check`; and
- the complete five-profile v9 Kinematic visual portfolio described above.

Render success, this implementer review, and valid manifests do not accept O2.
