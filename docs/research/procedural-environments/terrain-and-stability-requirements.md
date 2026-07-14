# M8 Terrain And Ground-Stability Requirements

Status: Proposed M8 acceptance requirements

## Purpose And Genesis Capability

M8 must generate collision-bearing residential terrain that exercises chassis,
wheel, stabilizer, and mast stability on more than a flat plane. Grass, gravel,
dirt, paving, driveways, and mixed garden ground may contain slope, cross-slope,
camber, low-frequency undulation, roots, ruts, settlement, depressions, and
surface transitions at scales relevant to the robot support footprint.

The official Genesis [terrain simulation and generation
guide](https://genesis-world.readthedocs.io/en/latest/user_guide/getting_started/terrain.html)
documents `gs.morphs.Terrain` as height-field geometry with a height map for
fast collision queries, a watertight mesh for collision/SDF generation, and a
simplified visual mesh. It supports custom height maps, grids of built-in
subterrains, and triangle-mesh-to-heightfield conversion. The pinned
`genesis-world==1.2.2` package exposes the documented height-field scales,
subterrain generators, UV scale, caching name, and terrain parameters.

Morph and material are distinct: the morph supplies shape/topology, while the
material selects physical behavior and solver. Genesis's [beyond-rigid-bodies
guide](https://genesis-world.readthedocs.io/en/latest/user_guide/getting_started/beyond_rigid_bodies.html)
documents MPM, PBD, and SPH materials and solvers. However, combinations are
capability constrained. In pinned 1.2.2 the `Terrain` morph is loaded by the
rigid terrain path and cannot be paired directly with an MPM or FEM material.
Soft ground therefore needs a separately supported Genesis soft-body
composition rather than assuming that changing the `Terrain` material is valid.

M8 must use these Genesis terrain facilities rather than hand-building a second
lawn height-field or terrain-mesh generator. The neutral scene selects a
versioned residential terrain profile and semantic intent; the Genesis adapter
maps it to supported `Terrain` subterrain families and parameters, then exports
the resulting height field and metadata through a simulator-neutral query and
evidence contract. Custom height maps are reserved for imported/measured
fixtures or terrain classes that a fixed Genesis built-in-capability evaluation
demonstrates cannot satisfy the required geometry and support-query tolerances—
not for reimplementing Genesis grass noise.

## Neutral Recipe And Materialized Height-Field Contract Checklist

- [ ] Represent every collision-bearing terrain patch with a stable ID, site
  frame, XY bounds, neutral residential profile, surface ownership, requested
  relief/difficulty bounds, horizontal/vertical scale, and Genesis-adapter
  capability revision.
- [ ] Map neutral profiles to version-pinned Genesis `Terrain` subterrain types
  and parameters inside the adapter; policy, runtime, and the residential scene
  grammar must not import or reproduce Genesis terrain-generator code.
- [ ] Record the Genesis seed, terrain options, subterrain arrangement and
  parameters, cache identity, material/solver profile, generated height-field
  content hash, and exact materialized height samples used by evaluation.
- [ ] Provide deterministic queries for height, surface normal, local gradient,
  slope/cross-slope, curvature or roughness metric, and owning semantic surface
  at arbitrary in-bounds XY positions.
- [ ] Keep geometric height/normal separate from appearance, friction/traction,
  soft-ground risk, traversability, water/mud risk, and operator-policy labels.
- [ ] Define explicit behavior for out-of-bounds queries, patch seams, holes,
  discontinuities, and overlap with steps, kerbs, retaining structures, drains,
  or other separately modelled geometry.
- [ ] Preserve terrain semantic IDs and expose materialized query results without
  leaking Genesis geometry indexes, SDF indexes, or cache paths into policy and
  runtime contracts.

## Residential Terrain Grammar Checklist

- [ ] Define a frontage fall axis from the stable primary-frontage house-pad
  datum—the support-surface height at the primary entrance approach anchor—to
  the road-surface datum where the site-access centreline meets the connected
  frontage road. Record horizontal run, signed elevation difference, and signed
  macro-grade angle; positive means the house is above the road. Do not infer
  this relationship from a profile label.
- [ ] Sample the house-to-road macro grade independently from local relief and
  cover near-level, `1-5 degree`, greater-than-`5`-through-`15-degree`, and
  greater-than-`15`-through-`30-degree` positive-grade bands. Clamp or reject
  values outside the declared `30-degree` capability instead of silently
  changing them.
- [ ] Keep houses level and plumb on level or explicitly stepped foundation
  pads; never rotate a house to follow the terrain angle. Resolve road-to-house
  elevation through coherent sloped lawns, drives or paths and, where required,
  landings, stairs, terraces and retaining structures rather than inserting an
  undeclared ramp.
- [ ] Preserve the sampled road, kerb, footpath, gate/drive entry, path, landing,
  threshold and foundation datums through terrain materialization. Validate
  every transition for cracks, floating edges, unintended overlaps, false
  ramps and implausible drainage traps within recorded tolerances.
- [ ] Configure Genesis flat, random-uniform, sloped, pyramid-sloped, wave,
  fractal, discrete-obstacle, stair, and stepping-stone terrain families—or a
  validated compatible subset—to produce bounded residential grade, cross-slope,
  camber, broad undulation, local relief, roots/ruts/depressions, and stress
  cases without duplicating their algorithms.
- [ ] Define lawn profiles by bounded Genesis terrain-family composition and
  parameters that yield plausible low-frequency unevenness, optional root-like
  rises, worn tracks, shallow hollows, edge settlement, and drainage fall.
- [ ] Define compact/loose gravel and dirt profiles through Genesis terrain and
  material parameters while keeping unmodelled particle motion, sinkage,
  displacement, and rut formation outside the rigid-heightfield claim.
- [ ] Generate hard-surface imperfections such as uneven slabs, shallow joints,
  patched tarmac, driveway fall, local repair lips, and drain approaches at
  task-relevant scale; use texture/normal maps only below the collision-clearance
  threshold.
- [ ] Compose terrain independently across front, side, and rear regions while
  validating plausible drainage direction, access connectivity, elevation
  transitions, and building/door/step relationships.
- [ ] Support mixed hard/soft boundaries, narrow firm strips, soft verges,
  planted no-go ground, tree-root regions, and local stabilizer exclusions.
- [ ] Use explicit geometry for vertical or multi-valued features that a height
  field cannot faithfully represent, including retaining-wall faces, overhangs,
  tunnels, undercuts, gratings, deep open drains, and structural step/kerb faces.
  Built-in stair/obstacle terrains may be used as stress profiles, not silently
  substituted for semantic residential structures.
- [ ] Reject or explicitly label unsupported terrain topology instead of
  flattening it into a height field.

## Grass And Genesis Soft-Ground Checklist

- [ ] Materialize grass support relief with `gs.morphs.Terrain`, using versioned
  Genesis terrain-family composition, amplitude/scale, maximum local grade,
  blending, and resolution parameters tied to the robot wheel and stabilizer
  footprint. Do not hand-model a grass height field or collision mesh.
- [ ] Model grass appearance separately using the M8 surface/texture and
  low-cost render-mesh pipeline; grass blades or visual clumps cannot provide
  collision support unless deliberately represented and validated as such.
- [ ] Attach bounded traction, wetness, softness, rut/sinkage risk, and support
  confidence semantics to grass regions. Treat rigid-terrain friction or
  `coup_softness` as ground compliance only if fixed-seed contact comparisons
  demonstrate the intended change in wheel/stabilizer support, chassis attitude,
  or stability authorization under the selected solver configuration.
- [ ] If deformable grass/soil response is required for an acceptance question,
  compose the Genesis-generated terrain profile with a supported localized
  Genesis MPM/FEM/PBD soft entity or other demonstrated Genesis body setup behind
  the adapter; do not implement a custom height-field or deformation solver.
- [ ] Do not accept the soft profile until fixed tests demonstrate compatible
  geometry/material composition, rigid-soft coupling, boundary/support behavior,
  deterministic stability outputs, and acceptable build/step/memory cost against
  the rigid height-field baseline. Do not assume every morph/material combination
  is supported.
- [ ] Treat unknown, saturated, visibly damaged, steep, highly uneven, or
  insufficiently observed grass conservatively through no-go, no-stabilize,
  reduced-speed, skip, or operator-review policy outcomes.
- [ ] Do not infer a safe stabilizer footing from the grass render material or
  nominal friction value alone; authorization requires geometric support,
  slope/roughness limits, confidence, and later validated load assumptions.

## Resolution And Geometry Validation Checklist

- [ ] Select horizontal scale from wheel, tyre/contact proxy, stabilizer-foot,
  chassis-clearance, and smallest required hazard dimensions rather than the
  Genesis default alone; record aliasing limits and deliberately unresolved
  features.
- [ ] Select vertical scale to preserve relevant relief without excessive
  quantization or SDF/build cost; include quantization error in stability and
  clearance margins.
- [ ] Validate finite bounded heights, maximum gradient, curvature/roughness,
  height discontinuities, patch continuity, sample dimensions, scale divisibility,
  origin/orientation, and absence of unintended needle-like height artifacts or
  pits.
- [ ] Validate that terrain simplification and Genesis materialization preserve
  sampled support heights/normals within documented tolerances at all wheel,
  stabilizer, route, approach, recovery, and collision-test locations.
- [ ] Detect terrain features narrower than the selected grid can resolve and
  reject, conservatively inflate, or materialize them as explicit geometry.
- [ ] Prevent visual terrain meshes, textures, or cached Genesis artifacts from
  being queried directly by policy; the adapter exports the canonical
  materialized height/query evidence through simulator-neutral contracts.

## Stability And Policy Checklist

- [ ] Evaluate chassis roll, pitch, clearance, wheel contact/support, and route
  feasibility over the height field rather than authorizing from a 2D polygon
  and nominal material label alone.
- [ ] Evaluate every candidate cleaning base pose using local terrain heights and
  normals at the wheel and stabilizer support locations, including unequal foot
  elevations and approach/deployment paths.
- [ ] Compute deterministic support-polygon and stability-margin evidence using
  the robot configuration, estimated centre of mass/load case, local support
  geometry, and declared uncertainty; do not treat all points beneath the
  chassis bounding box as support.
- [ ] Reject configurations with missing/floating contacts, excessive
  slope/cross-slope, insufficient clearance, invalid stabilizer reach, support
  on excluded/low-confidence ground, or a stability margin below the configured
  conservative threshold.
- [ ] Keep driving and mast-operation authorization separate: terrain that is
  traversable at reduced speed may still be invalid for stabilizer deployment or
  elevated cleaning.
- [ ] Record structured reason codes and evidence for terrain-driven route,
  approach, parking, stabilizer, mast, skip, recovery, and operator-review
  outcomes.

## Required Profiles And Evidence Checklist

- [ ] Fixed seed: `3-degree` continuous house-to-road fall with a raised house
  datum, coherent footpath/gate/drive joins, a valid route and a stable
  hardstanding cleaning pose.
- [ ] Fixed seed: `12-degree` house-to-road macro grade resolved by a sloped
  garden/drive plus entrance steps and landings; grade materially changes route
  or cleaning-base evidence relative to a flat approximation.
- [ ] Fixed seed: `30-degree` house-to-road macro grade with the house on an
  upper plumb-supporting pad and the frontage resolved by explicit terracing,
  retaining geometry and stairs. The scene must preserve a qualified spawn and
  safe retreat or a structured no-safe-access/manual outcome; it must not
  invent a traversable planar ramp.
- [ ] Fixed seed: mildly uneven dry lawn with a valid slow route and at least one
  stable hardstanding cleaning pose.
- [ ] Fixed seed: sloped or cross-sloped lawn where driving may be allowed but
  mast/stabilizer operation is rejected.
- [ ] Fixed seed: root-driven local rise and depression that changes wheel or
  stabilizer support relative to a planar approximation.
- [ ] Fixed seed: uneven gravel/dirt access with bounded roughness and a
  conservative speed/clearance outcome.
- [ ] Fixed seed: cambered or sloped driveway with unequal stabilizer heights and
  a measurable stability decision.
- [ ] Fixed seed: mixed hard/soft transition, narrow firm path, soft verge, and
  at least one pose rejected for partial support on unsuitable ground.
- [ ] Fixed seed: split levels, kerb/step/retaining geometry, and height-field
  patches joined to explicit structural geometry without cracks or false ramps.
- [ ] Fixed seed: intentionally unresolvable or unsupported terrain feature that
  fails validation with a stable reason instead of being flattened.
- [ ] Produce height, normal, slope/cross-slope, roughness, surface class,
  confidence, traversability, stabilizer suitability, support-point, contact,
  and stability-margin overlays for representative scenes.
- [ ] Produce actual Genesis road-facing and side-elevation review views for the
  `3`, `12`, and `30-degree` fixed cases, with overlays identifying the road,
  footpath, gate/drive entry, house/foundation, threshold and landing datums;
  frontage fall axis; signed macro grade; local grades; structural transitions;
  route; spawn; and accepted/rejected support poses.
- [ ] Compare neutral terrain queries with Genesis materialized heights,
  collision/contact observations, chassis attitude, wheel support, and
  stabilizer contact under recorded fixed seeds and tolerances.
- [ ] Benchmark height-field resolution and scene complexity against build,
  reset, step, collision-query, render, SDF, and memory cost before selecting
  M8 capability limits.
- [ ] Benchmark the required rigid Genesis `Terrain` grass profile against any
  proposed Genesis soft-material profile, recording solver/backend, simulation
  domain, grid/particle resolution, timestep/substeps, coupling, build/step cost,
  memory, determinism, and whether the added response changes a stability or
  authorization result enough to justify its cost.
- [ ] Include the smaller timestep, additional substeps, bounded solver domain,
  particle/grid density, and coupling overhead required by the selected Genesis
  beyond-rigid solver in the performance gate rather than comparing only mesh or
  height-field resolution.

## Completion Rule

M8 terrain is not complete when varied ground merely renders. Completion
requires Genesis-generated deterministic collision-bearing height fields,
explicit non-heightfield structures, surface-specific residential variation,
conservative grass/soft-ground semantics, resolution and approximation
evidence, stability-aware route and base-pose decisions, Genesis
contact/materialization comparisons, fixed failure profiles, diagnostic
overlays, and measured performance limits. Any soft-material profile is
Genesis-backed and separately benchmarked. It does not claim deformable soil
fidelity or physical stability readiness.
