# Tralee Residential Frontage References

Status: Research input
Captured source: Google Maps / Street View screenshots supplied by the project
owner
Added: 2026-07-12
Applies to: [P0 procedural residential environments](../../../software/implementation-plan.md#milestone-8-procedural-residential-environment-generation)

## Purpose And Use

These 12 screenshots complement the
[Dublin frontage set](../dublin-residential-frontages/README.md) with residential
configurations gathered in Tralee. They expand the scene grammar toward
detached houses, suburban pairs, bungalows, deeper garden setbacks, wide
driveways, conservatory/glazed extensions, mature vegetation, decorative
boundaries, and overhead utilities.

Use them as qualitative engineering references, not dimensional surveys or
calibrated site models. Hidden rear/side conditions, ownership, exact grades,
clearances, surface strength, and access rights cannot be established from
these views.

The source screenshots may be subject to Google imagery terms and third-party
rights. Keep them as internal research references. Do not use them as a
redistributable asset pack, simulator texture source, or cleared model-training
dataset without separate licensing review. Precise addresses are intentionally
not recorded. Several images contain source UI, map fragments, or a visible
person; the latter is treated only as an unlabeled transient protected-object
example and no identity is recorded.

The files are byte-for-byte copies of the supplied PNGs. Dimensions, source
filename mapping, and SHA-256 hashes are in [manifest.csv](./manifest.csv).

## Cross-Scene Findings

Compared with the Dublin set, these scenes often provide more frontage area,
but that area is not automatically usable:

- Detached and semi-detached houses create wider lots, side drives, side
  passages, and multiple plausible approach directions.
- Bungalows and extended houses produce wide, low facades with many panes and
  conservatory/porch glazing close to the base workspace.
- Driveways are frequently the main traversable region and may be occupied by
  one or more vehicles.
- Mature trees, deep hedges, topiary, and subdivided planted areas create
  strong occlusion and canopy/mast constraints despite generous lot size.
- Rendered walls, decorative piers, metal or timber gates, and picket fences
  create multiple frontage openings and narrow transitions.
- Curved walls, split drive/garden arrangements, deep setbacks, and corner or
  estate-road geometry require more than rectangular lot templates.
- Overhead wires and roadside utility poles introduce hazards absent from a
  ground-only obstacle model.
- Conservatories, glazed porches, and bay windows complicate target
  classification: not every visible pane belongs to the same cleanable facade
  plane or operating workflow.

The generator therefore needs a settlement-morphology dimension in addition
to garden composition: dense urban terrace, suburban semi-detached row,
detached lot, bungalow estate, and corner/edge lot should be composable families
with shared primitives rather than isolated handcrafted maps.

## Reference 1: Extended Detached House With Curved Boundaries

![Reference 1](./tralee-frontage-01.png)

Visible decomposition:

- Two-storey detached house with a wide dark single-storey front extension.
- Central entrance and broad concrete driveway/path rising from a metal gate.
- Low curved rendered walls with continuous trimmed hedges on both sides.
- Narrow grass/dirt strips interrupt the hardstanding near the entrance axis.
- Large mature trees enclose both sides and overhang the frontage.
- Side access appears present at right but is narrow and partly occluded.

Generator decomposition:

- `detached_house`, `full_width_front_extension`, `central_drive`,
  `curved_boundary_wall`, `paired_hedges`, `metal_gate`, `mixed_drive_grass`,
  `mature_tree_enclosure`, and `side_passage` components.
- Curved boundary segments and non-rectangular regions must be supported rather
  than approximated only by axis-aligned boxes.

Robot challenge:

- The drive is nominally wide but its usable stabilizer area is reduced by
  grass strips, hedges, gate geometry, and tree canopy.
- The extension places ground-floor glass close to the base while upper panes
  sit behind a projecting roof edge.

## Reference 2: Adjacent Detached Lots With Different Drive/Garden Use

![Reference 2](./tralee-frontage-02.png)

Visible decomposition:

- Two adjoining detached or closely spaced large houses with different facade
  and entrance layouts.
- Left lot has a wide dark driveway, parked car, porch/bay projections, and a
  dense hedge-front garden section.
- Right lot has a lawn, central/narrow entrance path, boundary wall, and a car
  parked across the front hardstanding/edge.
- Rendered walls and large piers split vehicular and pedestrian openings.
- Overhead utility line crosses the scene; adjacent houses continue beyond the
  frame.

Generator decomposition:

- `adjacent_detached_lots`, independent `driveway`, `lawn`, `hedge`, `path`,
  `porch_or_bay`, `rendered_wall`, `large_pier`, `parked_car`, and
  `overhead_utility` components.
- Lot-level land use varies independently even when houses share street rhythm.

Robot challenge:

- Open space on the neighbouring lot must not be borrowed for approach or mast
  clearance.
- Vehicles block different parts of each facade and can invalidate otherwise
  plausible approach poses.

## Reference 3: Tree-Enclosed Detached House With Gravel Forecourt

![Reference 3](./tralee-frontage-03.png)

Visible decomposition:

- Simple two-storey detached house centered on a relatively deep lot.
- Broad gravel or worn aggregate forecourt/drive with grass margins.
- One car parked near the front facade and another deep along the left side.
- Low rough masonry wall and open gateway at the footpath.
- Dense mature trees and evergreen vegetation on both sides and behind.
- Side routes exist visually but are heavily enclosed and partly hidden.

Generator decomposition:

- `deep_detached_lot`, `gravel_forecourt`, `open_gateway`, `rough_masonry_wall`,
  `multiple_parked_vehicles`, `grass_margin`, `side_drive`, and
  `dense_tree_boundary` components.
- Aggregate surface, wheel tracks/wear, and soft margins need distinct terrain
  semantics.

Robot challenge:

- Large nominal area still requires surface/support validation; gravel and
  grass may not support mast operation.
- Trees obscure side clearance and can constrain upper mast movement from
  several directions.

## Reference 4: Compact Semi-Detached Pair At A Road Edge

![Reference 4](./tralee-frontage-04.png)

Visible decomposition:

- Symmetrical/semi-detached two-storey pair with paired chimneys and varied
  arched/rectangular facade openings.
- Very shallow paved or gravel frontage behind low railings.
- Two cars parked immediately at the road/frontage edge.
- Narrow side gaps and a visible sloping road/landscape to the left/rear.
- Minimal vegetation and little private chassis-sized staging depth.

Generator decomposition:

- `compact_semi_pair`, `paired_chimneys`, `mixed_arch_openings`,
  `shallow_forecourt`, `low_railing`, `road_edge_parking`, `side_gap`, and
  `sloping_neighbourhood_context` components.

Robot challenge:

- Cars and public-road proximity can eliminate the apparent frontage workspace.
- Similar paired facades require reliable property and pane ownership.
- Distant/side terrain grade should influence neighbourhood geometry without
  being mistaken for an in-lot traversable slope.

## Reference 5: Hardscaped Semi-Detached Frontage With Projections

![Reference 5](./tralee-frontage-05.png)

Visible decomposition:

- Semi-detached or linked two-storey frontage with different brick/render
  vertical bays.
- Projecting porch roofs and a broad ground-floor window/bay.
- Almost complete brick-paved hardstanding from facade to road edge.
- Small planter/raised bed, narrow planted seams, dense hedge at right, and
  overhanging tree branches at left.
- No strong boundary between adjoining units at the frontage.

Generator decomposition:

- `linked_pair`, `brick_paved_forecourt`, `projecting_porch`,
  `ground_floor_bay`, `raised_planter`, `planting_seam`, `shared_open_frontage`,
  `hedge_boundary`, and `overhanging_canopy` components.

Robot challenge:

- Hardstanding does not imply free workspace: facade projections, property
  ambiguity, hedge, canopy, and road boundary remain active constraints.
- The planner must distinguish traversable surface from authorized property.

## Reference 6: Car-Occluded Close Frontage

![Reference 6](./tralee-frontage-06.png)

Visible decomposition:

- Cropped two-storey linked/terraced frontage with shallow brick paving.
- Projecting brick porch/entrance and large ground-floor window.
- Vehicle parked very close to the facade, occluding the lower workspace.
- Downpipes/service lines and small objects at the facade base.
- Little or no planted front garden in the visible region.

Generator decomposition:

- `close_linked_frontage`, `shallow_brick_paving`, `projecting_porch`,
  `large_ground_window`, `near_facade_vehicle`, `downpipe`, and
  `facade_base_clutter` components.

Robot challenge:

- A single parked car can remove the only base and stabilizer pose for several
  panes.
- Vehicle occlusion should affect perception and target reachability, not just
  path planning.

## Reference 7: Wide Gated Drives With Split Garden Treatments

![Reference 7](./tralee-frontage-07.png)

Visible decomposition:

- Large paired/semi-detached house with two independently treated facade halves.
- Two wide grey hardstanding/drive areas separated by decorative piers and
  gates.
- Left side includes a raised/edged planted garden and pots; right side includes
  a lawn/shrub bed and large timber side gate.
- Curved/sloped rendered walls, black decorative gate hardware, and mature
  trees on both sides.
- Forecourt appears to slope gently between house and road.

Generator decomposition:

- `large_semi_pair`, `dual_driveways`, `decorative_piers`, `metal_gates`,
  `raised_planted_bed`, `lawn_bed`, `timber_side_gate`, `curved_wall`,
  `drive_slope`, and `mature_side_trees` components.

Robot challenge:

- Wide gates improve chassis access but piers, slope, beds, furniture, and
  canopy still constrain mast poses.
- Each half may have different support suitability and access authorization.

## Reference 8: Gabled Detached House With Side Drive And Overhead Wires

![Reference 8](./tralee-frontage-08.png)

Visible decomposition:

- Detached two-storey gabled house with large ground-floor windows.
- Side driveway/hardstanding at left extending toward rear buildings.
- Small manicured lawn subdivided by low walls/edging and dense rounded shrubs.
- Low decorative rendered boundary with piers.
- Overhead wires cross above the frontage; neighbouring houses and distant
  terrain are visible.
- A person is visible near the entrance and is treated only as a transient
  protected-object observation.

Generator decomposition:

- `gabled_detached_house`, `side_drive_to_rear`, `small_subdivided_lawn`,
  `rounded_shrubs`, `low_rendered_wall`, `overhead_wires`,
  `neighbourhood_terrain_context`, and `transient_person` components.

Robot challenge:

- Overhead utilities require a mast exclusion volume, not only a 2D map label.
- A person forces stop/exclusion behavior and must not become static scenery.
- The side drive may be the best approach but creates shared front/rear routing.

## Reference 9: Bay Windows, Glazed Porch, And Picket Boundary

![Reference 9](./tralee-frontage-09.png)

Visible decomposition:

- Detached two-storey house with two projecting glazed bay/porch volumes.
- Ornamental entrance canopy/porch with many small glass panes.
- Narrow but deep planted front garden, lawn strips, flowers, climbing plants,
  and pots.
- White picket fence, gate/pier arrangement, and side brick-paved driveway.
- Overhead wires and nearby estate/neighbourhood context.

Generator decomposition:

- `detached_house`, `paired_glazed_bays`, `multi_pane_entrance_porch`,
  `ornamental_canopy`, `narrow_planted_garden`, `picket_fence`, `side_drive`,
  `climbing_vegetation`, and `overhead_wires` components.
- Pane groups need owning surface, cleanability class, and projection depth.

Robot challenge:

- Many panes lie on different planes and behind garden/fence constraints.
- Vegetation and delicate porch geometry require conservative collision margins.
- The system must not assume every small glazed panel belongs to the normal
  water-fed cleaning workflow.

## Reference 10: Bungalow With Glazed Front Extensions And Corner Context

![Reference 10](./tralee-frontage-10.png)

Visible decomposition:

- Single-storey bungalow with multiple glazed porch/conservatory-like front
  extensions.
- Low rendered wall and central timber gate.
- Narrow hedge and garden strip between wall and facade.
- Bins/storage/containers and small service objects near the right facade.
- Side garden/path and a road bend or corner-lot context to the right.
- Numerous narrow panes, doors, and roof/extension transitions.

Generator decomposition:

- `bungalow`, `multiple_glazed_front_extensions`, `low_wall`, `timber_gate`,
  `narrow_hedge_strip`, `service_clutter`, `side_garden`, and `corner_road`.
- Conservatory/porch glazing needs a separate target family and facade-plane
  model.

Robot challenge:

- The facade is low but geometrically complex and easily damaged.
- Glazed projections and doors leave little normal approach area.
- Corner-road proximity and the wall limit legal base placement.

## Reference 11: Bungalow Behind Partitioned Hedge Garden

![Reference 11](./tralee-frontage-11.png)

Visible decomposition:

- Attached/semi-detached bungalow with a shallow but densely partitioned garden.
- Tall trimmed hedges form side and internal boundaries around planted beds.
- Low rendered wall and narrow timber pedestrian gate at the footpath.
- Timber railings/fences, pots, flowers, and garden furniture or ornaments.
- Utility/street pole at the left frontage edge.

Generator decomposition:

- `semi_detached_bungalow`, `partitioned_hedge_garden`, `internal_garden_fence`,
  `narrow_pedestrian_gate`, `low_wall`, `dense_beds`, `garden_objects`, and
  `street_pole` components.
- Internal garden partitions are graph edges affecting connectivity, not only
  decorative vegetation.

Robot challenge:

- The property has visible open space but no obvious chassis-width route to the
  facade.
- Hedge and internal fences can make ground-floor windows unreachable without
  damaging the garden.

## Reference 12: Topiary-Dense Bungalow Frontages

![Reference 12](./tralee-frontage-12.png)

Visible decomposition:

- Two nearby bungalows in a suburban/estate arrangement.
- Front garden dominated by many trimmed shrubs/topiary of different sizes and
  shapes, with small lawn/soil gaps.
- Low white boundary wall and very narrow metal pedestrian gate.
- Hedge/retaining edges subdivide the front and side garden.
- Street/utility pole, broad footpath, neighbouring lot, and mature tree context.

Generator decomposition:

- `bungalow_estate`, `dense_topiary_population`, `small_soft_ground_gaps`,
  `low_wall`, `narrow_metal_gate`, `internal_hedge_or_retaining_edge`,
  `street_pole`, and `adjacent_bungalow` components.
- Vegetation density needs count, radius/volume, clearance, and occlusion
  distributions rather than a binary garden-present flag.

Robot challenge:

- The garden may be wholly unsuitable for chassis or stabilizer placement even
  though the facade is low and close.
- Dense shrubs obstruct lower panes and remove recovery space.

## Required Generator Consequences

Together with the Dublin set, these references add or strengthen:

- Settlement morphology: dense urban terrace, compact semi-detached pair,
  suburban semi row, detached lot, bungalow estate, and corner/edge lot.
- Building form: bungalow, two-storey detached/semi, full-width front extension,
  porch, bay, conservatory/glazed extension, gable, and side-drive facade.
- Lot depth and access: shallow/deep setback, single/dual drive, side drive to
  rear, open gateway, decorative gate, pedestrian-only gate, and shared/open
  frontage.
- Garden structure: curved walls, raised beds, picket fences, internal hedge
  partitions, topiary populations, mature-tree enclosure, and mixed lawn/drive.
- Occupancy: zero, one, or multiple vehicles positioned at the road, driveway,
  side access, or directly against the facade.
- Three-dimensional hazards: tree canopy, overhanging branches, overhead wires,
  poles, projecting glazed volumes, chimneys, and porch roofs.
- Target classification: primary facade pane, bay/porch pane, conservatory pane,
  door glazing, side-facade pane, occluded pane, and explicitly unsupported or
  skipped glass.

Fixed profiles should include a mature-tree-enclosed gravel lot, dual occupied
adjacent driveways, wide gated semi-detached drives, a car-occluded hardscape
frontage, a multi-glazed bungalow, a hedge-partitioned bungalow, and a
topiary-dense pedestrian-gate site. Generated scenes need not reproduce these
screenshots exactly; they must exercise the decomposed morphology and
constraints through the neutral scene grammar.
