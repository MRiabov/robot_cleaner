# Backyard Procedural Environment Requirements

Status: Owner-declared research requirement; no reference images supplied Added:
2026-07-12 Applies to:
[P0 procedural residential environments](../../software/implementation-plan.md#milestone-8-procedural-residential-environment-generation)

## Evidence Boundary

The project owner identified backyards/rear gardens as required operating
environments and previously described rear extensions, rear houses, side
entrances, irregular gardens, clutter, mixed ground, stairs, and elevation
changes. No backyard photographs or dimensional surveys accompany this
requirement set.

Nothing below is marked as visually observed. Every checkbox is an M8
implementation or policy/evaluation obligation derived from the declared
product environment. Check an item only when a simulator-neutral capability,
deterministic test, and review artifact demonstrate it. Future real-world
references should refine the distributions and fixed profiles without silently
invalidating the declared minimum coverage.

## Access And Topology Checklist

- [ ] Implement front-to-side-to-rear region connectivity with stable semantic
  identities and explicit property ownership.
- [ ] Implement narrow straight and turning side passages, side gates, rear
  gates, shared access, rear lanes/alleys where configured, and no-access cases.
- [ ] Implement tapered, L-shaped, subdivided, corner, deep, shallow, and
  otherwise irregular rear-lot geometry rather than only rectangular gardens.
- [ ] Implement connected and disconnected patios, lawns, beds, paths,
  outbuilding zones, storage zones, and utility zones.
- [ ] Implement single- and multi-level backyards with slopes, cross-slopes,
  steps, stairs, ramps, retaining walls, raised beds, kerbs, drops, and narrow
  landings.
- [ ] Implement rear and neighbouring houses, rear extensions, party/boundary
  walls, fences, hedges, gates, and occluding structures around the active lot.
- [ ] Validate a forward route, turning envelope, reversing route, or explicit
  no-turnaround retreat plan before autonomous entry.
- [ ] Validate that entry through a side passage does not imply the attached
  mast, stabilizers, or cleaning pose will fit in the rear work region.

## Ground, Surface, And Drainage Checklist

- [ ] Implement natural/manufactured stone, concrete, pavers, brick, gravel,
  compacted aggregate, dirt, mud-risk ground, lawn, soil beds, decking, and
  mixed/patchy combinations.
- [ ] Implement wet, mossy, shaded, worn, rutted, root-disturbed, soft-edge, and
  low-traction semantics without claiming calibrated soil or fluid physics.
- [ ] Implement material transitions, edging, lips, channels, drains, gullies,
  inspection covers, manholes, and local depressions that affect wheels or
  stabilizer placement.
- [ ] Implement standing-water/puddle exclusion semantics where configured,
  while keeping detailed water accumulation and drainage physics out of P0.
- [ ] Validate terrain continuity and support suitability independently; a
  geometrically traversable lawn or patio is not automatically safe for mast
  operation.

## Rear Building And Glazing Checklist

- [ ] Implement rear facades with ground-floor, upper-floor,
  lower-ground/basement, side-return, and extension windows.
- [ ] Implement back doors, French doors, sliding/patio doors, door glazing,
  bay projections, utility-room windows, and small service windows as distinct
  target/avoidance classes.
- [ ] Implement rear extensions, conservatories, sunrooms, lean-tos, canopies,
  porch roofs, flat roofs, gutters, soffits, and downpipes as collision and
  occlusion geometry.
- [ ] Implement sheds, greenhouses, garages, workshops, pergolas, covered
  storage, and other outbuildings with configurable cleanable/non-target panes.
- [ ] Validate target ownership and cleanability so greenhouse, conservatory,
  door, neighbouring, and fragile glazing are not silently treated as normal
  facade panes.
- [ ] Validate mast/head swept volume against roof edges, gutters, downpipes,
  extensions, fences, trees, and neighbouring structures.

## Vegetation And Overhead Checklist

- [ ] Implement mature and young trees with trunk, canopy, branch, root-area,
  occlusion, and protected-object geometry.
- [ ] Implement hedges, shrubs, climbing plants, vines, beds, planters, pots,
  vegetable plots, and dense/overgrown vegetation distributions.
- [ ] Implement clotheslines, rotary dryers, washing, cables, overhead wires,
  string lights, branches, and other elevated obstructions.
- [ ] Validate mast clearance in three dimensions; an open ground footprint
  cannot authorize motion through canopy, lines, wires, or overhangs.
- [ ] Validate that vegetation cannot be used as stabilizer support or crossed
  merely because its collision approximation is sparse.

## Clutter, Utility, And Protected-Object Checklist

- [ ] Implement bins, bicycles, scooters, toys, trampolines, play equipment,
  garden furniture, barbecues, fire pits, tools, ladders, hoses, reels, cables,
  pots, ornaments, and movable storage.
- [ ] Implement compost bins/heaps, water butts, tanks, oil/fuel tanks where
  configured, pumps, utility boxes, meters, outdoor taps, heat-pump/HVAC units,
  vents, drains, and service pipes.
- [ ] Implement pet equipment, temporary washing, bags, loose debris, building
  materials, and maintenance clutter as optional transient scene populations.
- [ ] Represent people, pets, fragile furniture, glass structures, fuel/utility
  equipment, ponds/water features, neighbouring property, and electrical
  equipment as protected objects or exclusion zones.
- [ ] Validate clutter density and placement against access and retreat; nominal
  profiles keep at least one declared task executable while blocked profiles
  record why they are not.
- [ ] Validate stale/occluded protected-object state conservatively rather than
  authorizing motion through an apparently empty rear garden.

## Mission And Recovery Checklist

- [ ] Validate complete side-access traversal into the backyard under the
  narrow-passage mobility profile, including mast-attached and mast-detached
  outcomes.
- [ ] Validate semantic work-region reconstruction after entering an occluded
  rear area without expanding into neighbouring gardens or public/rear lanes.
- [ ] Validate arrival, positioning, stabilizer deployment, pane selection,
  cleaning, retraction, and safe exit as separate feasibility gates.
- [ ] Validate cases where the backyard is reachable but one or more rear panes
  are unreachable, unsafe, occluded, or require manual completion.
- [ ] Validate stop, skip, retreat, no-turnaround reverse, local manual transit,
  and wait-for-operator outcomes without inventing a route through property or
  obstacles.
- [ ] Validate hose routing and snag/drag hazards plus internal-tank operation
  when the vehicle water hose cannot reach the rear work area.
- [ ] Preserve a validated escape/retreat path before mast operation; cleaning
  must not leave the chassis trapped behind a changed or blocked route.

## Required Fixed Profiles

- [ ] Narrow gated side passage into a mixed patio/lawn backyard with a valid
  reverse-only retreat.
- [ ] Split-level rear garden with steps, retaining walls, dense planting, and
  upper/lower rear facade targets.
- [ ] Rear extension/conservatory site with multi-plane glazing and restricted
  mast swept volume.
- [ ] Cluttered family backyard with furniture, toys, bins, hoses, rotary
  clothesline, and protected-object exclusions.
- [ ] Utility-dense backyard with shed, greenhouse, water storage, fuel/utility
  equipment, service pipes, drains, and limited stabilizer sites.
- [ ] Mature-tree/hedge-enclosed soft-ground backyard where access exists but no
  safe cleaning base pose is available.
- [ ] Shared or rear-lane access case where semantic boundary enforcement keeps
  neighbouring property and the lane outside autonomous task space.

## Completion Rule

Backyard coverage is not complete merely because the generator can place a
lawn behind a house. Completion requires compositional topology, access,
terrain/material, rear-building/glazing, vegetation/overhead, clutter/utility,
protected-object, mission, and recovery evidence across fixed and generated
profiles. Missing photographic evidence remains an evaluation limitation and
should be revisited before claims about representative real-world coverage.
