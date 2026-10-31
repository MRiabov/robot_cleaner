# Tralee Residential Frontage References

This is background: a research checklist, not a requirement. The
requirement derived from it is in the owning scene feature's
`requirements.md`, and a term it uses is defined in
[the glossary](../../../../../glossary.md).

## Purpose And Use

These 12 screenshots complement the
[Dublin frontage set](../dublin-residential-frontages/README.md) with
residential configurations gathered in Tralee. They expand the scene grammar
toward detached houses, suburban pairs, bungalows, deeper garden setbacks, wide
driveways, conservatory/glazed extensions, mature vegetation, decorative
garden walls, and overhead utilities.

Use them as qualitative engineering references, not dimensional surveys or
calibrated representations of the job site. Hidden rear/side conditions,
ownership, exact grades, clearances, ground bearing strength, and access rights
cannot be established from these views.

The source screenshots may be subject to Google imagery terms and third-party
rights. Keep them as internal research references. Do not use them as a
redistributable asset pack, simulator texture source, or cleared model-training
dataset without separate licensing review. Precise addresses are intentionally
not recorded. Several images contain source UI, map fragments, or a visible
person; the latter is treated only as an unlabeled transient protected-object
example and no identity is recorded.

The files are WebP recompressions of the supplied PNGs at their original pixel
dimensions. Dimensions, source filename mapping, and SHA-256 hashes of the
committed files are recorded in [manifest.csv](./manifest.csv).

Checklist semantics used below:

- `[x]` means the feature is visibly present in the supplied screenshot; it
  does not mean its dimensions or hidden geometry are known.
- `[ ]` under either implementation or policy/evaluation is a scene obligation.
  Check it only when the neutral scene grammar/materializer supports the scene
  and repeatable tests plus review notes prove the required behavior.

## Cross-Scene Findings

Compared with the Dublin set, these scenes often provide more frontage area,
but that area is not automatically usable:

- Detached and semi-detached houses create wider lots, side drives, side
  passages, and multiple plausible approach directions.
- Bungalows and extended houses produce wide, low front elevations with many
  panes and conservatory/porch glazing close to the base workspace.
- Driveways are frequently the main traversable region and may be occupied by
  one or more vehicles.
- Mature trees, deep hedges, topiary, and subdivided planted areas create
  strong occlusion and canopy/mast constraints despite generous lot size.
- Rendered walls, decorative piers, metal or timber gates, and picket fences
  create multiple frontage openings and narrow transitions.
- Curved walls, split drive/garden arrangements, deep setbacks, and corner or
  estate-road geometry require more than rectangular lot templates.
- Overhead wires and roadside utility poles introduce hazards absent from a
  ground-only obstacle data model.
- Conservatories, glazed porches, and bay windows complicate target
  classification: not every visible pane belongs to the same cleanable
  front-elevation plane or operating workflow.

The generator therefore needs a settlement-morphology dimension in addition
to garden composition: dense urban terrace, suburban semi-detached row,
detached lot, bungalow estate, and corner/edge lot should be composable families
with shared primitives rather than isolated handcrafted maps.

## Reference 1: Extended Detached House With Curved Boundaries

![Reference 1](./tralee-frontage-01.webp)

Observed checklist:

- [x] Two-storey detached house with a wide dark single-storey front extension.
- [x] Central entrance and broad concrete driveway/path rising from a metal
      gate.
- [x] Low curved rendered walls with continuous trimmed hedges on both sides.
- [x] Narrow grass/dirt strips interrupt the hardstanding near the entrance
      axis.
- [x] Large mature trees enclose both sides and overhang the frontage.
- [x] Side access appears present at right but is narrow and partly occluded.

Implementation checklist:

- [ ] Implement or validate: `detached_house`, `full_width_front_extension`,
      `central_drive`, `curved_boundary_wall`, `paired_hedges`, `metal_gate`,
      `mixed_drive_grass`, `mature_tree_enclosure`, and `side_passage`
      components.
- [ ] Implement or validate: Curved job site edge segments and non-rectangular
      regions must be supported rather than approximated only by axis-aligned
      boxes.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The drive is nominally wide but its
      usable stabilizer area is reduced by grass strips, hedges, gate geometry,
      and tree canopy.
- [ ] Validate policy/evaluation behavior: The extension places ground-floor
      glass close to the base while upper panes sit behind a projecting roof
      edge.

## Reference 2: Adjacent Detached Lots With Different Drive/Garden Use

![Reference 2](./tralee-frontage-02.webp)

Observed checklist:

- [x] Two adjoining detached or closely spaced large houses with different
      front-elevation and entrance arrangements.
- [x] Left lot has a wide dark driveway, parked car, porch/bay projections, and
      a dense hedge-front garden section.
- [x] Right lot has a lawn, central/narrow entrance path, property wall, and a
      car parked across the front hardstanding/edge.
- [x] Rendered walls and large piers split vehicular and pedestrian openings.
- [x] Overhead utility line crosses the scene; adjacent houses continue beyond
      the frame.

Implementation checklist:

- [ ] Implement or validate: `adjacent_detached_lots`, independent `driveway`,
      `lawn`, `hedge`, `path`, `porch_or_bay`, `rendered_wall`, `large_pier`,
      `parked_car`, and `overhead_utility` components.
- [ ] Implement or validate: Lot-level land use varies independently even when
      houses share street rhythm.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Open space on the neighbouring lot
      must not be borrowed for approach or mast clearance.
- [ ] Validate policy/evaluation behavior: Vehicles block different parts of
      each front elevation and can invalidate otherwise plausible approach
      poses.

## Reference 3: Tree-Enclosed Detached House With Gravel Forecourt

![Reference 3](./tralee-frontage-03.webp)

Observed checklist:

- [x] Simple two-storey detached house centered on a relatively deep lot.
- [x] Broad gravel or worn aggregate forecourt/drive with grass margins.
- [x] One car parked near the front elevation and another deep along the left
      side.
- [x] Low rough masonry wall and open gateway at the footpath.
- [x] Dense mature trees and evergreen vegetation on both sides and behind.
- [x] Side routes exist visually but are heavily enclosed and partly hidden.

Implementation checklist:

- [ ] Implement or validate: `deep_detached_lot`, `gravel_forecourt`,
      `open_gateway`, `rough_masonry_wall`, `multiple_parked_vehicles`,
      `grass_margin`, `side_drive`, and `dense_tree_boundary` components.
- [ ] Implement or validate: Aggregate paving, wheel tracks/wear, and soft
      margins need distinct terrain semantics.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Large nominal area still requires
      paving and support validation; gravel and grass may not support mast
      operation.
- [ ] Validate policy/evaluation behavior: Trees obscure side clearance and can
      constrain upper mast movement from several directions.

## Reference 4: Compact Semi-Detached Pair At A Road Edge

![Reference 4](./tralee-frontage-04.webp)

Observed checklist:

- [x] Symmetrical/semi-detached two-storey pair with paired chimneys and varied
  arched/rectangular front-elevation openings.
- [x] Very shallow paved or gravel frontage behind low railings.
- [x] Two cars parked immediately at the road/frontage edge.
- [x] Narrow side gaps and a visible sloping road/landscape to the left/rear.
- [x] Minimal vegetation and little private chassis-sized staging depth.

Implementation checklist:

- [ ] Implement or validate: `compact_semi_pair`, `paired_chimneys`,
      `mixed_arch_openings`, `shallow_forecourt`, `low_railing`,
      `road_edge_parking`, `side_gap`, and `sloping_neighbourhood_context`
      components.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Cars and public-road proximity can
      eliminate the apparent frontage workspace.
- [ ] Validate policy/evaluation behavior: Similar paired front elevations
      require reliable property and pane ownership.
- [ ] Validate policy/evaluation behavior: Distant/side terrain grade should
      influence neighbourhood geometry without being mistaken for an in-lot
      traversable slope.

## Reference 5: Hardscaped Semi-Detached Frontage With Projections

![Reference 5](./tralee-frontage-05.webp)

Observed checklist:

- [x] Semi-detached or linked two-storey frontage with different brick/render
  vertical bays.
- [x] Projecting porch roofs and a broad ground-floor window/bay.
- [x] Almost complete brick-paved hardstanding from the front elevation to the
      road edge.
- [x] Small planter/raised bed, narrow planted seams, dense hedge at right, and
  overhanging tree branches at left.
- [x] No strong job site edge between adjoining units at the frontage.

Implementation checklist:

- [ ] Implement or validate: `linked_pair`, `brick_paved_forecourt`,
      `projecting_porch`, `ground_floor_bay`, `raised_planter`, `planting_seam`,
      `shared_open_frontage`, `hedge_boundary`, and `overhanging_canopy`
      components.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Hardstanding does not imply free
      workspace: front-elevation projections, property ambiguity, hedge, canopy,
      and road job site edge remain active constraints.
- [ ] Validate policy/evaluation behavior: The planner must distinguish
      traversable paving from authorized property.

## Reference 6: Car-Occluded Close Frontage

![Reference 6](./tralee-frontage-06.webp)

Observed checklist:

- [x] Cropped two-storey linked/terraced frontage with shallow brick paving.
- [x] Projecting brick porch/entrance and large ground-floor window.
- [x] Vehicle parked very close to the front elevation, occluding the lower
      workspace.
- [x] Downpipes/utility lines and small items at the front-elevation base.
- [x] Little or no planted front garden in the visible region.

Implementation checklist:

- [ ] Implement or validate: `close_linked_frontage`, `shallow_brick_paving`,
      `projecting_porch`, `large_ground_window`, `near_facade_vehicle`,
      `downpipe`, and `facade_base_clutter` components.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: A single parked car can remove the
      only base and stabilizer pose for several panes.
- [ ] Validate policy/evaluation behavior: Vehicle occlusion should affect
      perception and target reachability, not just path planning.

## Reference 7: Wide Gated Drives With Split Garden Treatments

![Reference 7](./tralee-frontage-07.webp)

Observed checklist:

- [x] Large paired/semi-detached house with two independently treated
      front-elevation halves.
- [x] Two wide grey hardstanding/drive areas separated by decorative piers and
  gates.
- [x] Left side includes a raised/edged planted garden and pots; right side
      includes a lawn/shrub bed and large timber side gate.
- [x] Curved/sloped rendered walls, black decorative gate hardware, and mature
  trees on both sides.
- [x] Forecourt appears to slope gently between house and road.

Implementation checklist:

- [ ] Implement or validate: `large_semi_pair`, `dual_driveways`,
      `decorative_piers`, `metal_gates`, `raised_planted_bed`, `lawn_bed`,
      `timber_side_gate`, `curved_wall`, `drive_slope`, and `mature_side_trees`
      components.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Wide gates improve chassis access but
      piers, slope, beds, furniture, and canopy still constrain mast poses.
- [ ] Validate policy/evaluation behavior: Each half may have different support
      suitability and access authorization.

## Reference 8: Gabled Detached House With Side Drive And Overhead Wires

![Reference 8](./tralee-frontage-08.webp)

Observed checklist:

- [x] Detached two-storey gabled house with large ground-floor windows.
- [x] Side driveway/hardstanding at left extending toward rear buildings.
- [x] Small manicured lawn subdivided by low walls/edging and dense rounded
      shrubs.
- [x] Low decorative rendered wall with piers.
- [x] Overhead wires cross above the frontage; neighbouring houses and distant
  terrain are visible.
- [x] A person is visible near the entrance and is treated only as a transient
  protected-object sighting.

Implementation checklist:

- [ ] Implement or validate: `gabled_detached_house`, `side_drive_to_rear`,
      `small_subdivided_lawn`, `rounded_shrubs`, `low_rendered_wall`,
      `overhead_wires`, `neighbourhood_terrain_context`, and `transient_person`
      components.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Overhead utilities require a mast
      exclusion volume, not only a 2D map label.
- [ ] Validate policy/evaluation behavior: A person forces stop/exclusion
      behavior and must not become static scenery.
- [ ] Validate policy/evaluation behavior: The side drive may be the best
      approach but creates shared front/rear routing.

## Reference 9: Bay Windows, Glazed Porch, And Picket Fence

![Reference 9](./tralee-frontage-09.webp)

Observed checklist:

- [x] Detached two-storey house with two projecting glazed bay/porch volumes.
- [x] Ornamental entrance canopy/porch with many small glass panes.
- [x] Narrow but deep planted front garden, lawn strips, flowers, climbing
      plants, and pots.
- [x] White picket fence, gate/pier arrangement, and side brick-paved driveway.
- [x] Overhead wires and nearby estate/neighbourhood context.

Implementation checklist:

- [ ] Implement or validate: `detached_house`, `paired_glazed_bays`,
      `multi_pane_entrance_porch`, `ornamental_canopy`, `narrow_planted_garden`,
      `picket_fence`, `side_drive`, `climbing_vegetation`, and `overhead_wires`
      components.
- [ ] Implement or validate: Pane groups need owning pane surface,
      cleanability class, and projection depth.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: Many panes lie on different planes
      and behind garden/fence constraints.
- [ ] Validate policy/evaluation behavior: Vegetation and delicate porch
      geometry require conservative collision margins.
- [ ] Validate policy/evaluation behavior: The system must not assume every
      small glazed panel belongs to the normal water-fed cleaning workflow.

## Reference 10: Bungalow With Glazed Front Extensions And Corner Context

![Reference 10](./tralee-frontage-10.webp)

Observed checklist:

- [x] Single-storey bungalow with multiple glazed porch/conservatory-like front
  extensions.
- [x] Low rendered wall and central timber gate.
- [x] Narrow hedge and garden strip between wall and front elevation.
- [x] Bins/storage/containers and small utility items near the right front
      elevation.
- [x] Side garden/path and a road bend or corner-lot context to the right.
- [x] Numerous narrow panes, doors, and roof/extension transitions.

Implementation checklist:

- [ ] Implement or validate: `bungalow`, `multiple_glazed_front_extensions`,
      `low_wall`, `timber_gate`, `narrow_hedge_strip`, `service_clutter`,
      `side_garden`, and `corner_road`.
- [ ] Implement or validate: Conservatory/porch glazing needs a separate target
      family and front-elevation-plane data model.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The front elevation is low but
      geometrically complex and easily damaged.
- [ ] Validate policy/evaluation behavior: Glazed projections and doors leave
      little normal approach area.
- [ ] Validate policy/evaluation behavior: Corner-road proximity and the wall
      limit legal base placement.

## Reference 11: Bungalow Behind Partitioned Hedge Garden

![Reference 11](./tralee-frontage-11.webp)

Observed checklist:

- [x] Attached/semi-detached bungalow with a shallow but densely partitioned
      garden.
- [x] Tall trimmed hedges form the side and internal divisions around planted
      beds.
- [x] Low rendered wall and narrow timber pedestrian gate at the footpath.
- [x] Timber railings/fences, pots, flowers, and garden furniture or ornaments.
- [x] Utility/streetlight column at the left frontage edge.

Implementation checklist:

- [ ] Implement or validate: `semi_detached_bungalow`,
      `partitioned_hedge_garden`, `internal_garden_fence`,
      `narrow_pedestrian_gate`, `low_wall`, `dense_beds`, `garden_objects`, and
      `street_pole` components.
- [ ] Implement or validate: Internal garden partitions are graph edges
      affecting connectivity, not only decorative vegetation.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The property has visible open space
      but no obvious chassis-width route to the front elevation.
- [ ] Validate policy/evaluation behavior: Hedge and internal fences can make
      ground-floor windows unreachable without damaging the garden.

## Reference 12: Topiary-Dense Bungalow Frontages

![Reference 12](./tralee-frontage-12.webp)

Observed checklist:

- [x] Two nearby bungalows in a suburban/estate arrangement.
- [x] Front garden dominated by many trimmed shrubs/topiary of different sizes
      and shapes, with small lawn/soil gaps.
- [x] Low white property wall and very narrow metal pedestrian gate.
- [x] Hedge/retaining edges subdivide the front and side garden.
- [x] Streetlight/utility column, broad footpath, neighbouring lot, and mature
      tree context.

Implementation checklist:

- [ ] Implement or validate: `bungalow_estate`, `dense_topiary_population`,
      `small_soft_ground_gaps`, `low_wall`, `narrow_metal_gate`,
      `internal_hedge_or_retaining_edge`, `street_pole`, and `adjacent_bungalow`
      components.
- [ ] Implement or validate: Vegetation density needs count, radius/volume,
      clearance, and occlusion distributions rather than a binary garden-present
      flag.

Policy/evaluation checklist:

- [ ] Validate policy/evaluation behavior: The garden may be wholly unsuitable
      for chassis or stabilizer placement even though the front elevation is low
      and close.
- [ ] Validate policy/evaluation behavior: Dense shrubs obstruct lower panes and
      remove recovery space.

## Required Generator Consequences

Together with the Dublin set, these references add or strengthen:

- Settlement morphology: dense urban terrace, compact semi-detached pair,
  suburban semi row, detached lot, bungalow estate, and corner/edge lot.
- Building form: bungalow, two-storey detached/semi, full-width front extension,
  porch, bay, conservatory/glazed extension, gable, and side-drive front
  elevation.
- Lot depth and access: shallow/deep setback, single/dual drive, side drive to
  rear, open gateway, decorative gate, pedestrian-only gate, and shared/open
  frontage.
- Garden structure: curved walls, raised beds, picket fences, internal hedge
  partitions, topiary populations, mature-tree enclosure, and mixed lawn/drive.
- Occupancy: zero, one, or multiple vehicles positioned at the road, driveway,
  side access, or directly against the front elevation.
- Three-dimensional hazards: tree canopy, overhanging branches, overhead wires,
  lamp posts, projecting glazed volumes, chimneys, and porch roofs.
- Target classification: primary front-elevation pane, bay/porch pane,
  conservatory pane, door glazing, side-elevation pane, occluded pane, and
  explicitly unsupported or skipped glass.

Fixed profiles should include a mature-tree-enclosed gravel lot, dual occupied
adjacent driveways, wide gated semi-detached drives, a car-occluded hardscape
frontage, a multi-glazed bungalow, a hedge-partitioned bungalow, and a
topiary-dense pedestrian-gate job site. Generated scenes need not reproduce
these screenshots exactly; they must exercise the decomposed morphology and
constraints through the neutral scene grammar.

## Read next

- [The typology sets](../README.md)
- [Front garden](../../../features/front-garden/README.md)
- [House structure](../../../features/house-structure/README.md)
- [Openings](../../../features/openings/README.md)
