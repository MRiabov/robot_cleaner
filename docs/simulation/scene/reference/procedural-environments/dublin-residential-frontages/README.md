# Dublin Residential Frontage References

This is background: a research checklist, not a requirement. The
requirement derived from it is in the owning scene feature's
`requirements.md`, and a term it uses is defined in
[the glossary](../../../../../glossary.md).

## Purpose And Use

These 14 screenshots are real-world configuration references for procedural
residential scene generation. They demonstrate that representative
Dublin frontage scenarios are not clean, flat, empty concrete workspaces.

Use them to derive scene grammar, the dimensions the scene set must cover, fixed
regression cases, and review criteria. They are not dimensional surveys,
calibrated geometry, complete property documentation, proof of access rights,
or a review showing that the robot can safely clean the shown job sites.
Dimensions,
slopes, clearances, ownership, and hidden rear/side conditions cannot be
recovered reliably from these views.

The first 13 source screenshots may be subject to Google imagery terms and
third-party rights. Reference 14 was separately supplied by the project owner
with the label `Victoria Road 13, Dublin`; its original publisher and licence
were not provided. Keep all images as internal engineering research references.
Do not treat them as redistributable visual assets, a production texture
library, or a cleared model-training dataset without a separate licensing
review. Precise addresses are intentionally not inferred beyond the supplied
label. Image 1 contains a supplied opaque redaction and several screenshots
contain portions of the source UI.

The persisted files are WebP recompressions of the supplied PNGs at their
original pixel dimensions. Dimensions, source filename mapping, and SHA-256
hashes of the committed files are recorded in [manifest.csv](./manifest.csv).

Checklist semantics used below:

- `[x]` means the feature is visibly present in the supplied screenshot; it
  does not mean its dimensions or hidden geometry are known.
- `[ ]` under either implementation or policy/evaluation is a scene obligation.
  Check it only when the neutral scene grammar/materializer supports the scene
  and repeatable tests plus review records prove the required behavior.

## Cross-Scene Findings

The set requires the generator to compose more than house type and garden
material:

- Frontage setback ranges from almost zero to a shallow garden or driveway.
- The building entrance level may be near grade, raised by a few steps, or one
  full level above a lower-ground/basement frontage.
- Front access may be a wide driveway, narrow gate, shared path, steep stair,
  or effectively unavailable to the robot.
- Job-site-edge types include low or high masonry walls, brick piers, metal
  railings, gates, hedges, and combinations of these.
- Front elevations include flat walls, porches, entrance canopies, bay
  windows, arched openings, side walls, front-elevation projections, basement
  openings, downpipes, and other collision/occlusion geometry.
- The only plausible work area may already contain a car, bins, bicycles,
  plants, trees, lamp posts, furniture, or dense shrubs.
- Lawns and planted areas are frequently small, subdivided, raised/lowered, or
  separated from hardstanding by walls, railings, kerbs, or steps.
- Public footpaths and roads can lie immediately outside the job site edge, so
  surrounding space cannot be assumed available for mast positioning.
- Adjacent houses are close and often share party walls, drives, paths,
  frontage rhythm, or ambiguous visual edges.

These field observations support a region-and-relationship grammar. They do not
justify a finite list of complete frontage templates.

## Reference 1: Shallow Mixed Frontage With Redacted Context

![Reference 1](./dublin-frontage-01.webp)

Observed checklist:

- [x] Two-storey rendered residential row with a shallow setback.
- [x] Paved/hardstanding area at left with a car parked close to the front
      elevation.
- [x] Low masonry property walls, brick piers, and a narrow metal gate.
- [x] Narrow grass/soil strip with hedge or shrubs and an uneven maintained
      edge.
- [x] Multiple nearby parked vehicles and adjoining houses in the surrounding
  context.
- [x] A large opaque redaction prevents complete front-elevation and access
      interpretation.

Implementation checklist:

- [ ] Implement or validate: `terraced_or_linked_house`,
      `shallow_front_setback`, `driveway`, `narrow_garden_strip`, `low_wall`,
      `brick_pier`, `metal_gate`, `hedge`, and `parked_vehicle` regions/items.
- [ ] Implement or validate: Mixed hardstanding and soft ground with a narrow
      transition.
- [ ] Implement or validate: Explicit `unknown_or_occluded_region`; the
      generator/evaluator must not invent ground truth from the redacted area.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The parked car and job-site-edge
      funnel reduce chassis and stabilizer workspace.
- [ ] Validate policy/evaluation behavior: The narrow soft strip is not a
      substitute for a validated hardstanding pose.
- [ ] Validate policy/evaluation behavior: Occluded geometry should lower
      confidence or exclude the seed from tests requiring complete visual ground
      truth.

## Reference 2: Street Tree, Projecting Porch, And Occupied Drive

![Reference 2](./dublin-frontage-02.webp)

Observed checklist:

- [x] Closely spaced two-storey houses with mixed brick/render front-elevation
      treatment.
- [x] Projecting single-storey porch or front extension.
- [x] Car parked diagonally on patterned paving within the front drive.
- [x] High/medium masonry lot-edge walls with brick piers and narrow openings.
- [x] Mature street tree rooted in or beside a grass verge, with trunk and
      canopy crossing the frontage view.
- [x] Public footpath, verge, kerb/road context, and an adjacent parked car.

Implementation checklist:

- [ ] Implement or validate: `projecting_porch`, `occupied_driveway`,
      `masonry_boundary`, `street_tree`, `grass_verge`, `footpath`, `road`, and
      `adjacent_property` components.
- [ ] Implement or validate: Tree trunk, canopy, root area, and occlusion must
      be separate semantic geometry.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Car, tree, walls, and porch create
      overlapping chassis, stabilizer, camera, and mast constraints.
- [ ] Validate policy/evaluation behavior: Street-side positioning remains
      outside the property owner's work region unless separately authorized; it
      cannot be assumed because it looks open.

## Reference 3: Almost Fully Hardscaped Terraced Forecourts

![Reference 3](./dublin-frontage-03.webp)

Observed checklist:

- [x] Continuous two-storey terrace with different front-elevation/window/door
  treatments per dwelling.
- [x] Very shallow forecourts dominated by paving or concrete.
- [x] Low divider wall and pier between adjoining frontage regions.
- [x] Bin near a doorway and a vehicle intruding at the street edge.
- [x] Door, large ground-floor windows, porch/canopy, and window sill
      projections.

Implementation checklist:

- [ ] Implement or validate: `continuous_terrace`, `shallow_hardscape`,
      `shared_or_ambiguous_boundary`, `divider_wall`, `bin`, `street_vehicle`,
      and varied facade-bay components.
- [ ] Implement or validate: Hardscape material and drainage seams should not be
      represented as a single featureless plane.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: There may be enough nominal ground
      area but little clearance from glass, doors, bins, dividing walls, public
      space, or parked vehicles.
- [ ] Validate policy/evaluation behavior: Target ownership must distinguish
      visually similar adjoining dwellings.

## Reference 4: Narrow Side Passage And Small Walled Lawn

![Reference 4](./dublin-frontage-04.webp)

Observed checklist:

- [x] Adjacent two-storey houses with gabled roofs and different front
      extensions.
- [x] Narrow driveway/side passage between the houses.
- [x] Small rectangular lawn enclosed by low brick wall, piers, and metal
      railings or gates.
- [x] Paved entrance path, shallow steps, side-elevation window, porch, and
  front-elevation projections.
- [x] Public footpath and a nearby vehicle at the frontage edge.

Implementation checklist:

- [ ] Implement or validate: `semi_detached_or_close_pair`, `side_passage`,
      `small_lawn`, `paved_path`, `low_brick_wall`, `metal_gate`, `porch`, and
      `side_window` components.
- [ ] Implement or validate: Side access needs width, turn, overhang, gate, and
      swept-envelope parameters, not only a centerline.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The side passage may admit the
      chassis but reject the attached mast or a turn.
- [ ] Validate policy/evaluation behavior: Walls divide potential stabilizer
      support points from the approach path.

## Reference 5: Dense Shrub Occlusion Between Occupied Drives

![Reference 5](./dublin-frontage-05.webp)

Observed checklist:

- [x] Repeating two-storey frontage rhythm with shallow drives and low brick
      walls.
- [x] Dense flowering shrub occupying much of the central front garden and
  obscuring the lower front elevation.
- [x] Cars on adjacent drives plus an on-street vehicle in the foreground.
- [x] Narrow gaps between dwellings and/or between planted and paved areas.
- [x] Porch/canopy projections and varied doors/window groupings.

Implementation checklist:

- [ ] Implement or validate: `repeating_frontage_row`, `dense_shrub_mass`,
      `occluded_lower_facade`, `occupied_adjacent_driveways`, `low_wall`, and
      `street_vehicle` components.
- [ ] Implement or validate: Shrub geometry needs volume, visibility effect,
      protected area, and clearance rather than a flat decorative texture.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Vegetation blocks perception and
      usable base placement simultaneously.
- [ ] Validate policy/evaluation behavior: Adjacent driveways may be
      geometrically open but outside the allowed job site.

## Reference 6: Raised Ground Floor, Basement Windows, And Long Stairs

![Reference 6](./dublin-frontage-06.webp)

Observed checklist:

- [x] Red-brick terrace with stone lower-ground/base course.
- [x] Main entrances raised approximately one storey above the frontage by long,
  steep stair flights.
- [x] Lower-ground/basement windows below or beside the stairs.
- [x] Brick stair sidewalls, metal handrails/railings, narrow gates, bins, and a
  small planted strip.
- [x] On-street parking close to the job site edge and front-elevation
  downpipes/cables.

Implementation checklist:

- [ ] Implement or validate: `raised_ground_floor`, `lower_ground_level`,
      `basement_window`, `long_entrance_stair`, `stair_sidewall`, `handrail`,
      `lightwell_or_lower_strip`, `iron_boundary`, `bins`, and `street_parking`
      components.
- [ ] Implement or validate: Front-elevation targets require explicit elevation
      level and occlusion by stairs and railings.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The robot cannot treat the entrance
      stair as a normal path.
- [ ] Validate policy/evaluation behavior: Lower windows may be behind railings
      or below the base plane; upper windows require reach while street-side
      setup remains constrained.
- [ ] Validate policy/evaluation behavior: Stabilizer and mast swept-volume
      checks must include stairs, handrails, walls, bins, and cars.

## Reference 7: Asymmetric Raised Access With Dense Hedges

![Reference 7](./dublin-frontage-07.webp)

Observed checklist:

- [x] Red-brick terrace with raised arched doorways and tall sash windows.
- [x] Long stair at left and a different/partially visible access arrangement at
  right.
- [x] Lower-ground window near the base course.
- [x] Dense hedge/tree/shrub masses, railings, gate, bins, and a parked car at
      the street edge.
- [x] Narrow hardstanding/path areas between planted volumes.

Implementation checklist:

- [ ] Implement or validate: `asymmetric_unit_access`, `raised_door`,
      `arched_opening`, `basement_window`, `stair`, `dense_hedge`, `small_tree`,
      `bin`, `railing`, and `street_car`.
- [ ] Implement or validate: Adjoining units can share architectural style while
      varying access topology and vegetation independently.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Vegetation and railing occlude lower
      targets and restrict side clearance.
- [ ] Validate policy/evaluation behavior: Similar front-elevation rhythm
      increases the risk of selecting a pane on the wrong property.

## Reference 8: Small Garden With Streetlight, Bicycles, And Railings

![Reference 8](./dublin-frontage-08.webp)

Observed checklist:

- [x] Continuous red-brick terrace with arched paired door openings and tall
      sash windows.
- [x] Small lawn and planted beds behind iron railings.
- [x] Narrow central paths, hedges/shrubs, and bicycles stored near the
      entrances.
- [x] Tall streetlight column or utility column directly in front of the
      frontage.
- [x] On-street vehicle edge and close neighbouring units.

Implementation checklist:

- [ ] Implement or validate: `paired_terrace_units`, `arched_doors`,
      `small_lawn`, `iron_railing`, `narrow_path`, `bicycle_clutter`, `hedge`,
      `street_pole`, and `road_vehicle`.
- [ ] Implement or validate: The streetlight column must exist in both
      visibility and mast collision geometry.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Bicycles and planting can remove the
      only path-width margin.
- [ ] Validate policy/evaluation behavior: A streetlight column can block camera
      views and mast trajectories even when it lies outside the property owner's
      job site edge.

## Reference 9: High Opaque Wall And Narrow Gate

![Reference 9](./dublin-frontage-09.webp)

Observed checklist:

- [x] Rendered two-storey end/attached house with vertically stacked windows.
- [x] High rough masonry wall across most of the shallow frontage.
- [x] Very narrow metal side gate and small entrance forecourt.
- [x] Bicycle or similar clutter by the door.
- [x] Tree/shrub occlusion at left and a close side extension/adjoining
      structure at right.

Implementation checklist:

- [ ] Implement or validate: `high_opaque_wall`, `narrow_gate`,
      `tiny_forecourt`, `bicycle`, `end_terrace_side_context`, and
      `vegetation_occlusion` components.
- [ ] Implement or validate: Wall height and opacity affect the estimated map,
      not just collision.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The gate may be human-passable but
      robot-inaccessible.
- [ ] Validate policy/evaluation behavior: The wall blocks perception of terrain
      and obstacles inside the frontage.
- [ ] Validate policy/evaluation behavior: Lack of staging space should produce
      skip/manual-access outcomes rather than route invention.

## Reference 10: Split-Level Garden And Basement Opening

![Reference 10](./dublin-frontage-10.webp)

Observed checklist:

- [x] Brick front elevation with main entrance and windows raised above a
      lower-ground level.
- [x] Central steep stair with solid sidewalls and narrow top landing.
- [x] Lower-ground/basement window at right below the main front-elevation
      level.
- [x] Dense shrubs/flowers, hedge, bins or stored items, and narrow lower paths.
- [x] Retained/sloped planted areas around the stair.

Implementation checklist:

- [ ] Implement or validate: `split_level_front_garden`, `raised_entry`,
      `central_stair`, `stair_wall`, `basement_opening`, `retaining_edge`,
      `dense_planting`, and `storage_clutter`.
- [ ] Implement or validate: Height fields alone are insufficient for
      discontinuous stairs, retaining walls, landings, and lower-level target
      faces.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: No single flat support plane serves
      all targets.
- [ ] Validate policy/evaluation behavior: The stair and vegetation separate
      lower and upper front-elevation workspaces and may make both unreachable
      from the legal job site region.

## Reference 11: Shared Frontage With Lawn And Car Conversion

![Reference 11](./dublin-frontage-11.webp)

Observed checklist:

- [x] Red-brick terrace with two similar blue doors and repeated tall windows.
- [x] One frontage converted to a car driveway with a parked vehicle.
- [x] Adjacent frontage retains a lawn and narrow central path.
- [x] Metal gates/railings, low divider walls, bins, shrubs, and a tree at the
      edge.
- [x] Shared visual rhythm but different land use on adjoining lots.

Implementation checklist:

- [ ] Implement or validate: `terrace_pair`, `paired_doors`,
      `driveway_conversion`, `occupied_drive`, `retained_lawn`, `central_path`,
      `divider`, `gate`, `bin`, and `edge_tree`.
- [ ] Implement or validate: Lot edges and target ownership must remain
      explicit despite shared architecture and partially shared access
      appearance.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The open car side may be unavailable
      or occupied; the lawn side may be too soft or narrow for safe mast
      support.
- [ ] Validate policy/evaluation behavior: Similar doors/windows increase
      cross-property target ambiguity.

## Reference 12: Hedge-Enclosed Villa And Corner Context

![Reference 12](./dublin-frontage-12.webp)

Observed checklist:

- [x] Large red-brick house/villa with projecting ground-floor bay/porch
      volumes.
- [x] Tall, dense hedge wraps the frontage and side behind a low wall.
- [x] Narrow central metal gate and path through the hedge.
- [x] Corner or side-street context with adjacent institutional/residential
  buildings, signs, footpaths, kerbs, and overhead/street infrastructure.
- [x] Mature shrubs/trees and very limited visibility into the front garden.

Implementation checklist:

- [ ] Implement or validate: `detached_or_large_villa`, `projecting_bays`,
      `wraparound_hedge`, `corner_lot`, `narrow_gate`, `side_street`,
      `adjacent_buildings`, and `street_signage`.
- [ ] Implement or validate: Hedge height/volume and corner-lot job site
      edge topology are first-class.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Hedge and bays obstruct both
      perception and mast swept volume.
- [ ] Validate policy/evaluation behavior: The corner creates multiple visually
      open public approaches, none of which automatically belong to the work
      region.

## Reference 13: Near-Zero Setback With Bay Windows And Public Footpath

![Reference 13](./dublin-frontage-13.webp)

Observed checklist:

- [x] Red-brick urban front elevation with two projecting bay windows and an
      arched central entrance.
- [x] Very shallow gravel/soil strips behind iron railings.
- [x] Public footpath immediately outside the railings and road immediately
      beyond the kerb, including parking/traffic restrictions.
- [x] Side wall/road context and effectively no private chassis-sized front
      garden.
- [x] Sills, bay roofs, downpipes, pointed railing finials, and
  front-elevation ornament/projections.

Implementation checklist:

- [ ] Implement or validate: `zero_or_minimal_setback`, `projecting_bay_window`,
      `arched_entry`, `iron_railing`, `tiny_gravel_strip`, `immediate_footpath`,
      `road_edge`, and `corner_or_side_street` components.
- [ ] Implement or validate: Private, public, and building-envelope geometry are
      adjacent but must remain semantically distinct.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: There may be no legal or physically
      safe autonomous base pose for cleaning the frontage.
- [ ] Validate policy/evaluation behavior: Public footpath/road space cannot be
      appropriated as a planner workaround.
- [ ] Validate policy/evaluation behavior: Bay projections and railings
      complicate brush approach and mast collision checks even if a remote pose
      exists.

## Reference 14: Victoria Road 13 — Repeating Canted-Bay Terrace

![Victoria Road 13, Dublin](./dublin-victoria-road-13.webp)

Source label: `Victoria Road 13, Dublin`, supplied by the project owner. The
image is treated as a qualitative morphology reference for a representative
set of similar Dublin houses, not as a verified address or survey.

Observed checklist:

- [x] Repeating two-storey red-brick terrace with a shared front-elevation
      rhythm.
- [x] Each visible dwelling has a shallow ground-floor canted bay with one
  broad front window and narrower windows on the angled returns.
- [x] Bay windows have masonry bases, slim exterior frames and shallow flat
  caps below conventional first-floor windows.
- [x] Paired arched entrances sit between the bays, with neighbouring door and
  bay treatments varying inside the repeated terrace grammar.
- [x] The shallow planted frontage, hedge and path leave limited private setup
  space in front of the projecting glazing.

Implementation checklist:

- [x] Implement one-storey canted bays with three distinct window faces,
  physical masonry/frame members, a flat cap and exact 45-degree return walls.
- [x] Keep the bay open-backed and aligned to an actual front-elevation
      aperture.
- [x] Size the bay from its backing aperture and keep its complete structure
  inside the owning front elevation rather than crossing a terrace corner.
- [x] Retain the characteristic corner reveal, close the canted frame joints,
  and replace rather than conceal the backing front-elevation window assembly.
- [x] Build brick wall bands and piers around the three window openings, with
  profile-controlled punched and fuller-height glazing proportions.
- [ ] Implement or validate repeated terrace units in which adjoining dwellings
  independently select canted-bay and entrance treatments.
- [ ] Represent the arched paired entrances and shallow planted frontage
  without assuming dimensions from the photograph.

Policy/evaluation checklist:

- [ ] Validate three distinct approach normals and collision envelopes for the
  centre and return panes of each bay.
- [ ] Keep target ownership explicit where repeated neighbouring bays and
  windows have nearly identical appearance.
- [ ] Treat the hedge, path and shallow setback as constraints on chassis,
  stabilizer and mast placement rather than decorative context.

## Required Generator Consequences

This reference set adds the following minimum dimensions to the scene set:

- Grade topology: at-grade, few-step entry, raised ground floor, lower-ground
  or basement level, split-level garden, retaining wall, stair and landing.
- Setback topology: zero/minimal, shallow hardstanding, shallow garden,
  driveway, and frontage divided between several uses.
- Front-elevation topology: flat, porch/canopy, one-storey or full-height
  canted bay, arched opening, basement opening, side elevation, repeated
  terrace, and mixed adjoining front elevations.
- Access topology: wide/narrow gates, shared or ambiguous paths/drives, side
  passage, long stair, human-only access, and no autonomous access.
- Job site edge topology: low/high masonry, brick piers, railings, gates,
  dense hedges, and layered combinations.
- Occupancy/occlusion: cars, bins, bicycles, trees, shrubs, lamp posts,
  vegetation, stored items, redacted/unknown regions, and adjacent buildings.
- Outcome cases: valid approach, constrained approach, mast-detach/manual
  transit candidate, unreachable pane, skipped frontage, and no legal
  autonomous base pose.

The implementation should create dedicated regression profiles for raised
basement terraces, zero-setback bay-window frontages, occupied shallow drives,
high-wall/narrow-gate scenes, dense-hedge scenes, and mixed lawn/driveway
terrace rows. Generated scenes need not reproduce these screenshots exactly;
they must exercise the decomposed topology and constraints through the neutral
scene grammar.

## Read next

- [The typology sets](../README.md)
- [Front garden](../../../features/front-garden/README.md)
- [House structure](../../../features/house-structure/README.md)
- [Openings](../../../features/openings/README.md)
