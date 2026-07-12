# Dublin Residential Frontage References

Status: Research input
Captured source: Google Maps / Street View screenshots supplied by the project
owner
Added: 2026-07-12
Applies to: [P0 procedural residential environments](../../../software/implementation-plan.md#milestone-8-procedural-residential-environment-generation)

## Purpose And Use

These 13 screenshots are real-world configuration references for procedural
residential environment generation. They demonstrate that representative
Dublin frontage scenarios are not clean, flat, empty concrete workspaces.

Use them to derive scene grammar, coverage dimensions, fixed regression cases,
and review criteria. They are not dimensional surveys, calibrated geometry,
complete property records, proof of access rights, or evidence that the robot
can safely clean the shown sites. Dimensions, slopes, clearances, ownership,
and hidden rear/side conditions cannot be recovered reliably from these views.

The source screenshots may be subject to Google imagery terms and third-party
rights. Keep them as internal engineering research references. Do not treat
them as redistributable visual assets, a production texture library, or a
cleared model-training dataset without a separate licensing review. Precise
addresses are intentionally not recorded here. Image 1 contains a supplied
opaque redaction and several screenshots contain portions of the source UI.

The persisted files are byte-for-byte copies of the supplied PNGs. Dimensions,
source filename mapping, and SHA-256 hashes are recorded in
[manifest.csv](./manifest.csv).

## Cross-Scene Findings

The set requires the generator to compose more than house type and garden
material:

- Frontage setback ranges from almost zero to a shallow garden or driveway.
- The building entrance level may be near grade, raised by a few steps, or one
  full level above a lower-ground/basement frontage.
- Front access may be a wide driveway, narrow gate, shared path, steep stair,
  or effectively unavailable to the robot.
- Boundary types include low or high masonry walls, brick piers, metal
  railings, gates, hedges, and combinations of these.
- Facades include flat walls, porches, entrance canopies, bay windows, arched
  openings, side walls, facade projections, basement openings, downpipes, and
  other collision/occlusion geometry.
- The only plausible work area may already contain a car, bins, bicycles,
  plants, trees, poles, furniture, or dense shrubs.
- Lawns and planted areas are frequently small, subdivided, raised/lowered, or
  separated from hardstanding by walls, railings, kerbs, or steps.
- Public footpaths and roads can lie immediately outside the boundary, so
  surrounding space cannot be assumed available for mast positioning.
- Adjacent houses are close and often share party walls, drives, paths,
  frontage rhythm, or ambiguous visual boundaries.

These observations support a region-and-relationship grammar. They do not
justify a finite list of complete frontage templates.

## Reference 1: Shallow Mixed Frontage With Redacted Context

![Reference 1](./dublin-frontage-01.png)

Visible decomposition:

- Two-storey rendered residential row with a shallow setback.
- Paved/hardstanding area at left with a car parked close to the facade.
- Low masonry boundary walls, brick piers, and a narrow metal gate.
- Narrow grass/soil strip with hedge or shrubs and an uneven maintained edge.
- Multiple nearby parked vehicles and adjoining houses in the surrounding
  context.
- A large opaque redaction prevents complete facade and access interpretation.

Generator decomposition:

- `terraced_or_linked_house`, `shallow_front_setback`, `driveway`,
  `narrow_garden_strip`, `low_wall`, `brick_pier`, `metal_gate`, `hedge`, and
  `parked_vehicle` regions/objects.
- Mixed hardstanding and soft ground with a narrow transition.
- Explicit `unknown_or_occluded_region`; the generator/evaluator must not
  invent ground truth from the redacted area.

Robot challenge:

- The parked car and boundary funnel reduce chassis and stabilizer workspace.
- The narrow soft strip is not a substitute for a validated hardstanding pose.
- Occluded geometry should lower confidence or exclude the seed from tests
  requiring complete visual ground truth.

## Reference 2: Street Tree, Projecting Porch, And Occupied Drive

![Reference 2](./dublin-frontage-02.png)

Visible decomposition:

- Closely spaced two-storey houses with mixed brick/render facade treatment.
- Projecting single-storey porch or front extension.
- Car parked diagonally on patterned paving within the front drive.
- High/medium masonry boundaries with brick piers and narrow openings.
- Mature street tree rooted in or beside a grass verge, with trunk and canopy
  crossing the frontage view.
- Public footpath, verge, kerb/road context, and an adjacent parked car.

Generator decomposition:

- `projecting_porch`, `occupied_driveway`, `masonry_boundary`, `street_tree`,
  `grass_verge`, `footpath`, `road`, and `adjacent_property` components.
- Tree trunk, canopy, root area, and occlusion must be separate semantic
  geometry.

Robot challenge:

- Car, tree, walls, and porch create overlapping chassis, stabilizer, camera,
  and mast constraints.
- Street-side positioning remains outside the customer work region unless
  separately authorized; it cannot be assumed because it looks open.

## Reference 3: Almost Fully Hardscaped Terraced Forecourts

![Reference 3](./dublin-frontage-03.png)

Visible decomposition:

- Continuous two-storey terrace with different facade/window/door treatments
  per dwelling.
- Very shallow forecourts dominated by paving or concrete.
- Low divider wall and pier between adjoining frontage regions.
- Bin near a doorway and a vehicle intruding at the street edge.
- Door, large ground-floor windows, porch/canopy, and window sill projections.

Generator decomposition:

- `continuous_terrace`, `shallow_hardscape`, `shared_or_ambiguous_boundary`,
  `divider_wall`, `bin`, `street_vehicle`, and varied facade-bay components.
- Hardscape material and drainage seams should not be represented as a single
  featureless plane.

Robot challenge:

- There may be enough nominal ground area but little clearance from glass,
  doors, bins, dividing walls, public space, or parked vehicles.
- Target ownership must distinguish visually similar adjoining dwellings.

## Reference 4: Narrow Side Passage And Small Walled Lawn

![Reference 4](./dublin-frontage-04.png)

Visible decomposition:

- Adjacent two-storey houses with gabled roofs and different front extensions.
- Narrow driveway/side passage between the houses.
- Small rectangular lawn enclosed by low brick wall, piers, and metal railings
  or gates.
- Paved entrance path, shallow steps, side-facade window, porch, and facade
  projections.
- Public footpath and a nearby vehicle at the frontage edge.

Generator decomposition:

- `semi_detached_or_close_pair`, `side_passage`, `small_lawn`, `paved_path`,
  `low_brick_wall`, `metal_gate`, `porch`, and `side_window` components.
- Side access needs width, turn, overhang, gate, and swept-envelope parameters,
  not only a centerline.

Robot challenge:

- The side passage may admit the chassis but reject the attached mast or a turn.
- Walls divide potential stabilizer support points from the approach path.

## Reference 5: Dense Shrub Occlusion Between Occupied Drives

![Reference 5](./dublin-frontage-05.png)

Visible decomposition:

- Repeating two-storey frontage rhythm with shallow drives and low brick walls.
- Dense flowering shrub occupying much of the central front garden and
  obscuring the lower facade.
- Cars on adjacent drives plus an on-street vehicle in the foreground.
- Narrow gaps between dwellings and/or between planted and paved areas.
- Porch/canopy projections and varied doors/window groupings.

Generator decomposition:

- `repeating_frontage_row`, `dense_shrub_mass`, `occluded_lower_facade`,
  `occupied_adjacent_driveways`, `low_wall`, and `street_vehicle` components.
- Shrub geometry needs volume, visibility effect, protected area, and clearance
  rather than a flat decorative texture.

Robot challenge:

- Vegetation blocks perception and usable base placement simultaneously.
- Adjacent driveways may be geometrically open but outside the allowed site.

## Reference 6: Raised Ground Floor, Basement Windows, And Long Stairs

![Reference 6](./dublin-frontage-06.png)

Visible decomposition:

- Red-brick terrace with stone lower-ground/base course.
- Main entrances raised approximately one storey above the frontage by long,
  steep stair flights.
- Lower-ground/basement windows below or beside the stairs.
- Brick stair sidewalls, metal handrails/railings, narrow gates, bins, and a
  small planted strip.
- On-street parking close to the boundary and facade downpipes/cables.

Generator decomposition:

- `raised_ground_floor`, `lower_ground_level`, `basement_window`,
  `long_entrance_stair`, `stair_sidewall`, `handrail`, `lightwell_or_lower_strip`,
  `iron_boundary`, `bins`, and `street_parking` components.
- Facade targets require explicit elevation level and occlusion by stairs and
  railings.

Robot challenge:

- The robot cannot treat the entrance stair as a normal path.
- Lower windows may be behind railings or below the base plane; upper windows
  require reach while street-side setup remains constrained.
- Stabilizer and mast swept-volume checks must include stairs, handrails, walls,
  bins, and cars.

## Reference 7: Asymmetric Raised Access With Dense Hedges

![Reference 7](./dublin-frontage-07.png)

Visible decomposition:

- Red-brick terrace with raised arched doorways and tall sash windows.
- Long stair at left and a different/partially visible access arrangement at
  right.
- Lower-ground window near the base course.
- Dense hedge/tree/shrub masses, railings, gate, bins, and a parked car at the
  street edge.
- Narrow hardstanding/path areas between planted volumes.

Generator decomposition:

- `asymmetric_unit_access`, `raised_door`, `arched_opening`, `basement_window`,
  `stair`, `dense_hedge`, `small_tree`, `bin`, `railing`, and `street_car`.
- Adjoining units can share architectural style while varying access topology
  and vegetation independently.

Robot challenge:

- Vegetation and railing occlude lower targets and restrict side clearance.
- Similar facade rhythm increases the risk of selecting a pane on the wrong
  property.

## Reference 8: Small Garden With Pole, Bicycles, And Railings

![Reference 8](./dublin-frontage-08.png)

Visible decomposition:

- Continuous red-brick terrace with arched paired door openings and tall sash
  windows.
- Small lawn and planted beds behind iron railings.
- Narrow central paths, hedges/shrubs, and bicycles stored near the entrances.
- Tall streetlight or utility pole directly in front of the frontage.
- On-street vehicle edge and close neighbouring units.

Generator decomposition:

- `paired_terrace_units`, `arched_doors`, `small_lawn`, `iron_railing`,
  `narrow_path`, `bicycle_clutter`, `hedge`, `street_pole`, and `road_vehicle`.
- The pole must exist in both visibility and mast collision geometry.

Robot challenge:

- Bicycles and planting can remove the only path-width margin.
- A street pole can block camera views and mast trajectories even when it lies
  outside the customer boundary.

## Reference 9: High Opaque Wall And Narrow Gate

![Reference 9](./dublin-frontage-09.png)

Visible decomposition:

- Rendered two-storey end/attached house with vertically stacked windows.
- High rough masonry wall across most of the shallow frontage.
- Very narrow metal side gate and small entrance forecourt.
- Bicycle or similar clutter by the door.
- Tree/shrub occlusion at left and a close side extension/adjoining structure at
  right.

Generator decomposition:

- `high_opaque_wall`, `narrow_gate`, `tiny_forecourt`, `bicycle`,
  `end_terrace_side_context`, and `vegetation_occlusion` components.
- Boundary height and opacity affect reconstruction, not just collision.

Robot challenge:

- The gate may be human-passable but robot-inaccessible.
- The wall blocks perception of terrain and obstacles inside the frontage.
- Lack of staging space should produce skip/manual-access outcomes rather than
  route invention.

## Reference 10: Split-Level Garden And Basement Opening

![Reference 10](./dublin-frontage-10.png)

Visible decomposition:

- Brick facade with main entrance and windows raised above a lower-ground level.
- Central steep stair with solid sidewalls and narrow top landing.
- Lower-ground/basement window at right below the main facade level.
- Dense shrubs/flowers, hedge, bins or stored items, and narrow lower paths.
- Retained/sloped planted areas around the stair.

Generator decomposition:

- `split_level_front_garden`, `raised_entry`, `central_stair`, `stair_wall`,
  `basement_opening`, `retaining_edge`, `dense_planting`, and `storage_clutter`.
- Height fields alone are insufficient for discontinuous stairs, retaining
  walls, landings, and lower-level target faces.

Robot challenge:

- No single flat support plane serves all targets.
- The stair and vegetation separate lower and upper facade workspaces and may
  make both unreachable from the legal site region.

## Reference 11: Shared Frontage With Lawn And Car Conversion

![Reference 11](./dublin-frontage-11.png)

Visible decomposition:

- Red-brick terrace with two similar blue doors and repeated tall windows.
- One frontage converted to a car driveway with a parked vehicle.
- Adjacent frontage retains a lawn and narrow central path.
- Metal gates/railings, low divider walls, bins, shrubs, and a tree at the edge.
- Shared visual rhythm but different land use on adjoining lots.

Generator decomposition:

- `terrace_pair`, `paired_doors`, `driveway_conversion`, `occupied_drive`,
  `retained_lawn`, `central_path`, `divider`, `gate`, `bin`, and `edge_tree`.
- Lot boundaries and target ownership must remain explicit despite shared
  architecture and partially shared access appearance.

Robot challenge:

- The open car side may be unavailable or occupied; the lawn side may be too
  soft or narrow for safe mast support.
- Similar doors/windows increase cross-property target ambiguity.

## Reference 12: Hedge-Enclosed Villa And Corner Context

![Reference 12](./dublin-frontage-12.png)

Visible decomposition:

- Large red-brick house/villa with projecting ground-floor bay/porch volumes.
- Tall, dense hedge wraps the frontage and side behind a low wall.
- Narrow central metal gate and path through the hedge.
- Corner or side-street context with adjacent institutional/residential
  buildings, signs, footpaths, kerbs, and overhead/street infrastructure.
- Mature shrubs/trees and very limited visibility into the front garden.

Generator decomposition:

- `detached_or_large_villa`, `projecting_bays`, `wraparound_hedge`, `corner_lot`,
  `narrow_gate`, `side_street`, `adjacent_buildings`, and `street_signage`.
- Hedge height/volume and corner-lot boundary topology are first-class.

Robot challenge:

- Hedge and bays obstruct both perception and mast swept volume.
- The corner creates multiple visually open public approaches, none of which
  automatically belong to the work region.

## Reference 13: Near-Zero Setback With Bay Windows And Public Footpath

![Reference 13](./dublin-frontage-13.png)

Visible decomposition:

- Red-brick urban facade with two projecting bay windows and an arched central
  entrance.
- Very shallow gravel/soil strips behind iron railings.
- Public footpath immediately outside the railings and road immediately beyond
  the kerb, including parking/traffic restrictions.
- Side wall/road context and effectively no private chassis-sized front garden.
- Sills, bay roofs, downpipes, railing spikes, and facade ornament/projections.

Generator decomposition:

- `zero_or_minimal_setback`, `projecting_bay_window`, `arched_entry`,
  `iron_railing`, `tiny_gravel_strip`, `immediate_footpath`, `road_edge`, and
  `corner_or_side_street` components.
- Private, public, and building-envelope geometry are adjacent but must remain
  semantically distinct.

Robot challenge:

- There may be no legal or physically safe autonomous base pose for cleaning
  the frontage.
- Public footpath/road space cannot be appropriated as a planner workaround.
- Bay projections and railings complicate brush approach and mast collision
  checks even if a remote pose exists.

## Required Generator Consequences

This reference set adds the following minimum coverage dimensions to M8:

- Grade topology: at-grade, few-step entry, raised ground floor, lower-ground
  or basement level, split-level garden, retaining wall, stair and landing.
- Setback topology: zero/minimal, shallow hardstanding, shallow garden,
  driveway, and frontage divided between several uses.
- Facade topology: flat, porch/canopy, projecting bay, arched opening, basement
  opening, side facade, repeated terrace, and mixed adjoining facades.
- Access topology: wide/narrow gates, shared or ambiguous paths/drives, side
  passage, long stair, human-only access, and no autonomous access.
- Boundary topology: low/high masonry, brick piers, railings, gates, dense
  hedges, and layered combinations.
- Occupancy/occlusion: cars, bins, bicycles, trees, shrubs, poles, vegetation,
  stored items, redacted/unknown regions, and adjacent buildings.
- Outcome coverage: valid approach, constrained approach, mast-detach/manual
  transit candidate, unreachable pane, skipped frontage, and no legal
  autonomous base pose.

The implementation should create dedicated regression profiles for raised
basement terraces, zero-setback bay-window frontages, occupied shallow drives,
high-wall/narrow-gate sites, dense-hedge sites, and mixed lawn/driveway terrace
rows. Generated scenes need not reproduce these screenshots exactly; they must
exercise the decomposed topology and constraints through the neutral scene
grammar.
