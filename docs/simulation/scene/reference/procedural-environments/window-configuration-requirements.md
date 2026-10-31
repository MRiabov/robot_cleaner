# Procedural Window Configuration Requirements

This is background: a research checklist, not a requirement. The
requirement derived from it is in the owning scene feature's
`requirements.md`, and a term it uses is defined in
[the glossary](../../../../glossary.md).

## Purpose

Residential windows have substantially more than ten useful configurations. The
scene must not represent them with a short enum of complete window templates. It
requires a compositional window-assembly grammar that can generate many shapes
and forms while retaining exact semantic pane geometry for cleaning, collision,
reachability, perception, and pane coverage evaluation.

The grammar separates:

- The front-elevation opening and its outer edge.
- Frame, reveal, sill, lintel, trim, mullion, transom, and bar geometry.
- The pane/cell topology inside the frame.
- Fixed versus operable members and opening mechanism.
- Projection or recession relative to the front elevation.
- Glazing treatment, visibility, and semantic cleanability.
- Current condition, such as closed, open, occluded, damaged, or excluded.
- Elevation, owning front elevation or structure, target ownership, and approach
  geometry.

New combinations of supported primitives should require data/grammar
composition, not another hard-coded whole-window type.

## Opening Shape Checklist

- [ ] Support square, standard rectangular, wide/landscape, tall/narrow, and
  strip/ribbon openings with continuous size/aspect-ratio ranges.
- [ ] Support arched, round-headed, segmental-arched, and openings with a
  separate arched fanlight/toplight region.
- [ ] Support circular/oculus, semicircular, elliptical, triangular/gable,
  trapezoidal, and other bounded polygonal openings where configured.
- [ ] Support compound opening outlines assembled from rectangular and curved
  sections without self-intersection or zero-area cells.
- [ ] Support paired or grouped openings separated by front-elevation structure
      rather than forcing them into one frame.
- [ ] List unsupported curves/polygons explicitly in the generator capability
  manifest instead of approximating them silently as rectangles.

## Pane And Frame Topology Checklist

Implemented opening baseline: ordinary Irish-profile windows include mirrored
68/32 full-height vertical splits. Dublin references 6–13 supply the tall
two-part sash proportions; Dublin 1–5 and Tralee 1–6 supply unequal, three-light
and picture-with-sidelight groups; Tralee 5–8 and 11 supply repeated
three/four-light and shallow-toplight arrangements. Their pane spans and
off-centre members are derived from one general positive row/column-weight grid,
which also retains two-over-two and three-row examples. Offset junctions and
nested frames remain open below.

Implemented glazing reference detail: Tralee reference 07 visibly uses
Georgian-style internal grids within its broader structural lights. The
reference profile and the operable-window review profile now carry stable-ID
UPVC bars inside the glazing volume. They are explicitly `between-glass-grid`
and `KINEMATIC_VISUAL`: they remain visible to perception without becoming
colliders, protected obstacles, pane partitions, or breaks in the cleanable area
or the job specification. Exterior astragals and true divided lights remain
separate open work.

- [ ] Support one-pane, two-pane, three-pane, four-pane, and arbitrary bounded
  multi-pane assemblies.
- [ ] Support regular row/column grids and irregular subdivisions with unequal
  cell widths/heights.
- [ ] Support vertical mullions, horizontal transoms, crossed subdivisions,
  offset junctions, nested frames, and border/sidelight/toplight cells.
- [ ] Support central picture panes surrounded by smaller operable or fixed
  panes.
- [ ] Support paired, tripled, ribbon, clerestory, and stacked window groups.
- [ ] Support true divided lights, Georgian/astragal bars, leaded grids, and
  other decorative strip arrangements with configurable bar count, width,
  depth, profile, orientation, spacing, intersections, and irregularity.
- [ ] Distinguish structural glazing bars, exterior surface-applied or bonded
  strips, removable/snap-on strips, between-glass strips, and purely printed or
  visual grids. Do not infer physical cleaning geometry from appearance alone.
- [ ] Build exterior surface-applied strips as projecting collision and
  protected-object geometry; build between-glass or printed decoration
  as visual-only detail that does not falsely obstruct the exterior glass.
- [ ] Support bay, box-bay, bow, oriel, corner, and other multi-plane assemblies
  with stable pane transforms and projection depth.
- [ ] Support conservatory, sunroom, porch, curtain-wall, and glazed-extension
  assemblies without treating the entire glass wall as one pane.
- [ ] Support door-adjacent sidelights, transoms, and door glazing as separate
  semantic families from normal front-elevation windows.
- [ ] Preserve stable opening, frame, cell, pane, and glazing identifiers
  independent of mesh order or simulator backend entity indexes.

## Operating-Style Checklist

- [ ] Support fixed panes.
- [ ] Support side-hung casement panes with left/right handing.
- [ ] Support top-hung awning and bottom-hung hopper panes.
- [ ] Support tilt-and-turn and other multi-mode casements where configured.
- [ ] Support single-hung and double-hung vertical sash windows.
- [ ] Support horizontal sliding windows with two or more tracks/panels.
- [ ] Support pivot windows with horizontal or vertical pivot axes.
- [ ] Support louvred/jalousie windows as repeated slat assemblies where they
  materially affect perception or cleaning access.
- [ ] Support mixed fixed/operable cells inside one opening.
- [ ] Capture hinge/slide/pivot axis, travel limits, opening direction, current
  position, and swept volume for every operable member.

## Front-Elevation Depth And Projection Checklist

- [ ] Support flush-mounted, shallow-reveal, deep-reveal, and deeply recessed
  windows.
- [ ] Support protruding frames, stone/render surrounds, trim, lintels, arches,
  sills, sill lips, aprons, and projecting ledges.
- [ ] Support bay/bow/oriel projections, angled side panes, bay roofs, and the
  wall/foundation geometry below them.
- [ ] Support basement/lightwell windows, raised-ground-floor windows, dormer
  windows, side-return windows, and windows above/behind extensions.
- [ ] Support overhangs, porch/conservatory roofs, gutters, downpipes, vents,
  cables, railings, and vegetation that partially obstruct an otherwise valid
  window approach.
- [ ] Preserve exact pane plane, outward normal, reveal depth, sill depth, and
  facade-relative transform for path planning and pane coverage evaluation.

## Glazing And Appearance Checklist

- [ ] Support clear, reflective, tinted, frosted/privacy, patterned, wired,
  leaded/decorative, coloured/stained, and opaque/covered glazing semantics.
- [ ] Support curtains, blinds, shutters, screens, bars/grilles, stickers,
  interior darkness/lighting, and partial visual occlusion independently of
  physical pane geometry.
- [ ] Vary decorative-strip colour, finish, weathering, bevel/profile, sealant,
  and contrast while preserving whether the strip is exterior, internal, or
  between glazing layers as ground truth.
- [ ] Support clean, dirty, wet, sprayed, glare/reflection-heavy, and
  low-visibility visual conditions for later perception evaluation without
  claiming physical dirt-removal realism.
- [ ] Vary frame material/appearance such as painted timber, uPVC, aluminium,
  metal, stone surround, and mixed replacement frames without changing pane
  identity semantics.
- [ ] Vary frame thickness, colour, weathering, seal/gasket appearance, and
  front-elevation contrast within bounded visual profiles.

## Condition And Exception Checklist

- [ ] Support closed, slightly open, partly open, and fully open positions with
  explicit movable geometry and swept volume.
- [ ] Support inward- and outward-opening members; outward members become
  collision/protected-object geometry.
- [ ] Support missing, cracked, broken, boarded/covered, heavily obstructed, or
  construction-state panes as non-routine exception profiles.
- [ ] Support open curtains/blinds versus visually closed/opaque interiors
  independently of the window-open condition.
- [ ] Support flower boxes, pots, ornaments, air vents, cables, alarms, lights,
  satellite/utility fixtures, and other sill/frame-adjacent obstacles.
- [ ] Support explicit `cleanable`, `skip`, `manual_review`, `do_not_clean`, and
  `unsupported_geometry` outcomes at opening and pane level.

## Semantic And Cleaning Contract Checklist

- [ ] Represent the front-elevation opening, frame, mullions/transoms/bars,
      glass panes, operable members, sill/reveal, and nearby obstacles as
      distinct semantics.
- [ ] Assign every cleanable pane exact 2D pane-local geometry plus a stable 3D
      transform, outward normal, approach vector, and owning structure or front
      elevation.
- [ ] Keep frame and bar regions outside the cleanable glass area while allowing
  a separate frame-cleaning policy later.
- [ ] Subtract exterior surface-mounted strip footprints plus the configured
  head-clearance margin from cleanable glass, yielding separate bounded regions
  or islands even when the underlying sheet of glass is physically continuous.
- [ ] Keep between-glass and printed decorative strips inside the cleanable
      exterior pane surface while retaining their visual labels for perception
      tests.
- [ ] Generate bounded start/retraction poses and candidate approach regions per
  pane or multi-pane assembly rather than per front elevation only.
- [ ] Validate brush/head footprint, overlap, and path clipping against
  non-rectangular and multi-cell glass geometry.
- [ ] Reject any cleaning path that crosses or contacts an exterior decorative
  strip, and return a structured skip/manual-review outcome when the residual
  glass channels or islands cannot accommodate the cleaning-head footprint.
- [ ] Validate swept volume against reveals, sills, frames, open casements,
      bars, bay roofs, adjacent panes, railings, vegetation, and front-elevation
      fixtures.
- [ ] Treat glass on different bay/conservatory planes as separate targets even
  when it belongs to one architectural assembly.
- [ ] Prevent a prediction from merging across mullions, frames, doors,
  neighbouring properties, or unsupported glazing families.
- [ ] Preserve generator ground truth separately from model-backed prediction
      output so false merges, missed panes, and incorrect ownership remain
      measurable.

## Geometry Validation Checklist

- [ ] Reject non-finite, self-intersecting, inverted, zero-area, or
  out-of-opening pane geometry with stable reason codes.
- [ ] Reject panes, bars, mullions, transoms, frames, or operable members that
  overlap illegally or escape their owning assembly.
- [ ] Enforce positive minimum frame/bar/pane dimensions and configurable
  manufacturability/visibility limits without claiming physical standards.
- [ ] Validate that subdivisions exactly cover their declared glazed region
  without unintended gaps or double-covered areas.
- [ ] Validate consistent winding, coordinate frame, outward normal, and
  facade-relative transforms across all generated planes.
- [ ] Validate operable-member travel and swept volume for every declared open
  condition.
- [ ] Validate collision geometry for reachable frames, sills, reveals,
  open members, and projections; distant neighbourhood windows may remain
  visual-only under the scene interaction-role rules.

## Required Window Families

The policy qualification suite is not capped at ten. It must collectively cover
at least the following families, with multiple dimensional and condition
variants:

- [ ] Single fixed rectangular/picture window.
- [ ] Paired and tripled fixed/casement arrangements.
- [ ] Unequal multi-cell casement assembly with top/bottom or side subdivisions.
- [ ] Single- and double-hung sash arrangements.
- [ ] Horizontal sliding and tilt/turn arrangements.
- [ ] Top-hung awning, bottom-hung hopper, and pivot arrangements.
- [ ] Georgian/leaded multi-light window.
- [ ] Visually similar comparison cases for true divided lights, exterior
  surface-applied strips, and between-glass/printed grids, proving that only
  physically projecting exterior members split or exclude pane coverage.
- [ ] Arched or segmental-arched window and separate fanlight/toplight.
- [ ] Circular, elliptical, triangular/gable, trapezoidal, or polygonal window.
- [ ] Large central picture pane with smaller surrounding cells.
- [ ] Deeply recessed window with substantial reveal/sill.
- [ ] Basement/lightwell and raised-ground-floor window.
- [ ] Projecting box bay, angled bay, bow, and oriel/corner assembly.
- [ ] Porch, conservatory, sunroom, or glazed-extension multi-plane assembly.
- [ ] Door glazing with sidelights/transom, kept distinct from front-elevation
      windows.
- [ ] Dormer, side-return, clerestory/ribbon, and above-extension window.
- [ ] Partly open outward casement with collision/swept-volume implications.
- [ ] Frosted, reflective, curtained/blinded, screened/barred, or otherwise
  visibility-degraded glazing.
- [ ] Obstructed sill/frame with pots, boxes, fixtures, vegetation, or cables.
- [ ] Broken/covered/unsupported/no-clean exception outcome.

## Diversity And Measurement Checklist

- [ ] Generate/property-test combinations across shape, aspect ratio,
  subdivision topology, operating style, projection/reveal, glazing treatment,
  condition, elevation, obstruction, and cleanability dimensions.
- [ ] Produce a pane coverage matrix mapping each primitive and relationship to
  fixed seeds plus semantic IDs.
- [ ] Measure pairwise or stronger cross-dimensional pane coverage so a long
      list of isolated templates cannot satisfy diversity by itself.
- [ ] Produce overview, front-elevation normal, oblique, and cleaning-head
  camera renders for representative assemblies.
- [ ] Produce geometry overlays showing the opening outline, frames, pane IDs,
  outward normals, approach vectors, decorative-strip physical class,
  head-clearance dilation, resulting cleanable islands, and excluded regions.
- [ ] Demonstrate repeatable regeneration and stable identities for every
  fixed profile.
- [ ] Demonstrate planning and pane coverage on non-rectangular and multi-plane
  targets, plus safe rejection for unsupported or obstructed configurations.

## Definition Of Done

Window diversity is not finished when ten or any other fixed number of meshes
render successfully. Finishing it requires an extensible assembly grammar,
semantic and geometric validation, broad primitive range, cross-dimensional
combinations, repeatable measurements, and correct cleaning/safety behavior.
Any implementation limits remain explicit in the versioned capability manifest
and produce structured skip/unsupported outcomes rather than silent geometry
simplification.
