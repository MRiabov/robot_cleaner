# Terrain and ground-stability checklist

This is background: a research checklist, not a requirement. The
requirement derived from it is in the owning scene feature's
`requirements.md`, and a term it uses is defined in
[the glossary](../../../../glossary.md).

## Purpose

The scene must generate collision-bearing residential terrain that exercises
chassis, wheel, stabilizer, and mast stability on more than a flat plane. Grass,
gravel, dirt, paving, driveways, and mixed garden ground may contain slope,
cross-slope, camber, low-frequency undulation, roots, ruts, settlement,
depressions, and ground-material transitions at scales relevant to the robot
support footprint.

The legacy simulator backend
[terrain simulation and generation guide](https://genesis-world.readthedocs.io/en/latest/user_guide/getting_started/terrain.html)
documents `gs.morphs.Terrain` as height-field geometry with a height map for
fast collision queries, a watertight mesh for collision/SDF generation, and a
simplified visual mesh. It supports custom height maps, grids of built-in
subterrains, and triangle-mesh-to-heightfield conversion. The pinned legacy
`genesis-world==1.2.2` package exposed the documented height-field scales,
subterrain generators, UV scale, caching name, and terrain parameters.

Morph and material are distinct: the morph supplies shape/topology, while the
material selects physical behavior and solver. simulator backend's
[beyond-rigid-bodies guide](https://genesis-world.readthedocs.io/en/latest/user_guide/getting_started/beyond_rigid_bodies.html)
documents MPM, PBD, and SPH materials and solvers. However, combinations are
capability constrained. In pinned 1.2.2 the `Terrain` morph is loaded by the
rigid terrain path and cannot be paired directly with an MPM or FEM material.
Soft ground therefore needs a separately supported simulator backend soft-body
composition rather than assuming that changing the `Terrain` material is valid.

The scene must use these simulator backend terrain facilities rather than
hand-building a second lawn height-field or terrain-mesh generator. Every scene
compiles exactly one canonical height map spanning the declared ground footprint
and materializes it as exactly one native `gs.morphs.Terrain` entity. Road,
footpath, verge, active and neighbouring lots, drives, paths, lawns, dirt,
gravel, gardens and other ordinary single-valued ground are regions of that map,
not separate terrain entities, planes, or supporting boxes. The neutral scene
selects versioned residential region profiles and semantic intent; the simulator
backend adapter uses supported `Terrain` families and parameters to produce
component relief, blends it repeatably with the job site's macro ground shape,
and exports the one final map and metadata through a simulator-neutral query and
measurement contract. The compiler does not reimplement simulator backend grass
or other built-in relief algorithms.

## Neutral Recipe And Final Height-Field Contract Checklist

- [ ] Represent the entire declared scene ground footprint with one stable
      scene-base height-map ID, job site frame, XY bounds, origin, sample
      dimensions, horizontal/vertical scale, integral samples, content digest,
      and simulator backend- adapter capability revision.
- [ ] Represent public/property-owner/neighbour ownership,
      concrete/grass/gravel/dirt and other ground classes, relief profiles,
      confidence and support intent as regions or shaded layers on the one
      map. Do not create a terrain, plane, box, slab, or hidden support body
      per region.
- [ ] Compose the house, garden/front-yard/backyard region trees, structures,
      vegetation, vehicles, clutter and every other placed scene object on top
      of the scene-base map. Each scene object has a terrain support sample or
      an explicit attachment to an owning structure; none introduces an implicit
      ground body.
- [ ] Map neutral profiles to version-pinned simulator backend `Terrain`
      subterrain types and parameters inside the adapter; policy, runtime, and
      the residential scene grammar must not import or reproduce simulator
      backend terrain-generator code.
- [ ] Keep the simulator backend seed, terrain options, source-region
      arrangement and relief parameters, blend rules, cache identity,
      material/solver profile, the single final height-map content hash, exact
      final height samples, and the single native simulator backend terrain
      locator used by evaluation.
- [ ] Provide fixed queries for height, normal, local gradient,
  slope/cross-slope, curvature or roughness metric, and owning semantic ground
  class at arbitrary in-bounds XY positions.
- [ ] Keep geometric height/normal separate from appearance, friction/traction,
  soft-ground risk, traversability, water/mud risk, and operator-policy labels.
- [ ] Define explicit behavior for out-of-bounds queries, semantic-region blend
  transitions, discontinuities, and overlap with steps, kerbs, retaining
  structures, drains, or other separately modelled geometry.
- [ ] Reject multiple native terrain entities, incomplete height-map extent,
  ground-support boxes or planes, and coincident alternative ground support at
  the same elevation. Intended foundation-on-terrain contact is not duplicate
  ground authority.
- [ ] Preserve terrain semantic IDs and expose the height-field query results
      without leaking simulator backend geometry indexes, SDF indexes, or cache
      paths into policy and runtime contracts.

## Residential Terrain Grammar Checklist

- [ ] Define a frontage fall axis from the stable primary-frontage house-pad
  datum—the support-surface height at the primary entrance approach anchor—to
  the road-surface datum where the site-access centreline meets the connected
  frontage road. Note the horizontal run, signed elevation difference, and
  signed macro-grade angle; positive means the house is above the road. Do not
  infer this relationship from a profile label.
- [ ] Define the ordinary default elevation law as
  `road_height = base_height` and
  `house_pad_height = base_height + signed_house_offset`. Sample the offset
  deterministically from a versioned zero-centred truncated normal distribution
  with default `sigma = 0.5 m` and bounds `[-1.5 m, +1.5 m]`; keep its
  parameters and sampling revision. For clamped progress `t` in `[0, 1]` along
  the road-to-house run, use quintic smoothstep
  `s(t) = 6t^5 - 15t^4 + 10t^3` and
  `z_macro(t) = road_height + s(t) * signed_house_offset`.
- [ ] Compose seeded surface-specific relief into the same final height map.
  Concrete, grass, gravel, dirt and every other supported ground profile has
  distinct recorded amplitude, wavelength/correlation, spectrum and edge-
  blending parameters. Relief must not move level foundation pads or exact
  road, threshold, landing, route and drainage datums outside tolerance.
- [ ] Sample the house-to-road macro grade independently from local relief and
  cover near-level, `1-5 degree`, greater-than-`5`-through-`15-degree`, and
  greater-than-`15`-through-`30-degree` frontage grade bands. Clamp or reject
  values outside the declared `30-degree` capability or any result with
  `abs(house_pad_height - road_height) > 1.5 m` instead of silently changing
  them. Steep grades use shorter horizontal runs, landings, stairs, terraces or
  retaining transitions; they do not increase the total elevation bound.
- [ ] Permit fixed scene-set profiles to condition sign, frontage grade band and
      transition form for mandatory job condition quotas, while recording the
      conditioning and retaining the same `1.5 m` elevation bound. Do not report
      such a case as an unconditioned sample from the ordinary default
      distribution.
- [ ] Keep houses level and plumb on level or explicitly stepped foundation
  pads; never rotate a house to follow the terrain angle. Resolve road-to-house
  elevation through coherent sloped lawns, drives or paths and, where required,
  landings, stairs, terraces and retaining structures rather than inserting an
  undeclared ramp.
- [ ] Preserve the sampled road, kerb, footpath, gate/drive entry, path,
      landing, threshold and foundation datums through terrain construction.
      Validate every transition for cracks, floating edges, unintended overlaps,
      false ramps and implausible drainage traps within recorded tolerances.
- [ ] Configure simulator backend flat, random-uniform, sloped, pyramid-sloped,
      wave, fractal, discrete-obstacle, stair, and stepping-stone terrain
      families—or a validated compatible subset—to produce bounded residential
      grade, cross-slope, camber, broad undulation, local relief,
      roots/ruts/depressions, and stress cases without duplicating their
      algorithms.
- [ ] Define lawn profiles by bounded simulator backend terrain-family
      composition and parameters that yield plausible low-frequency unevenness,
      optional root-like rises, worn tracks, shallow hollows, edge settlement,
      and drainage fall.
- [ ] Define compact/loose gravel and dirt profiles through simulator backend
      terrain and material parameters while keeping unmodelled particle motion,
      sinkage, displacement, and rut formation outside the rigid-heightfield
      claim.
- [ ] Generate hard-surface imperfections such as uneven slabs, shallow joints,
      patched tarmac, driveway fall, local repair lips, and drain approaches at
      task-relevant scale; use texture/normal maps only below the
      collision-clearance threshold.
- [ ] Compose independently selected front, side, rear, public and neighbouring
  region profiles into the one final height map while validating plausible
  drainage direction, access connectivity, elevation transitions, and
  building/door/step relationships.
- [ ] Support mixed hard/soft transitions, narrow firm strips, soft verges,
  planted no-go ground, tree-root regions, and local stabilizer exclusions.
- [ ] Use explicit geometry for vertical or multi-valued features that a height
      field cannot faithfully represent, including retaining-wall faces,
      overhangs, tunnels, undercuts, gratings, deep open drains, and structural
      step/kerb faces. Built-in stair/obstacle terrains may be used as stress
      profiles, not silently substituted for semantic residential structures.
- [ ] Reject or explicitly label unsupported terrain topology instead of
  flattening it into a height field.

## Grass And simulator backend Soft-Ground Checklist

- [ ] Build grass support relief with `gs.morphs.Terrain`, using versioned
      simulator backend terrain-family composition, amplitude/scale, maximum
      local grade, blending, and resolution parameters tied to the robot wheel
      and stabilizer footprint. Do not hand-model a grass height field or
      collision mesh.
- [ ] Build grass appearance separately using the scene appearance/texture and
  low-cost render-mesh process; grass blades or visual clumps cannot provide
  collision support unless deliberately represented and validated as such.
- [ ] Attach bounded traction, wetness, softness, rut/sinkage risk, and support
  confidence semantics to grass regions. Treat rigid-terrain friction or
  `coup_softness` as ground compliance only if fixed-seed contact comparisons
  demonstrate the intended change in wheel/stabilizer support, chassis attitude,
  or stability authorization under the selected solver configuration.
- [ ] If deformable grass/soil response is required for an acceptance question,
      compose the simulator backend-generated terrain profile with a supported
      localized simulator backend MPM/FEM/PBD soft entity or other demonstrated
      simulator backend body setup behind the adapter; do not implement a custom
      height-field or deformation solver.
- [ ] Do not accept the soft profile until fixed tests demonstrate compatible
      geometry/material composition, rigid-soft coupling, rigid/soft edge
      behavior, repeatable stability outputs, and acceptable
      build/step/memory cost against the rigid height-field baseline. Do not
      assume every morph/material combination is supported.
- [ ] Treat unknown, saturated, visibly damaged, steep, highly uneven, or
  insufficiently observed grass conservatively through no-go, no-stabilize,
  reduced-speed, skip, or operator-review policy outcomes.
- [ ] Do not infer a safe stabilizer footing from the grass render material or
  nominal friction value alone; authorization requires geometric support,
  slope/roughness limits, confidence, and later validated load assumptions.

## Resolution And Geometry Validation Checklist

- [ ] Select horizontal scale from wheel, tyre/contact proxy, stabilizer-foot,
      chassis-clearance, and smallest required hazard dimensions rather than the
      simulator backend default alone; note aliasing limits and deliberately
      unresolved features.
- [ ] Select vertical scale to preserve relevant relief without excessive
  quantization or SDF/build cost; include quantization error in stability and
  clearance margins.
- [ ] Validate finite bounded heights, maximum gradient, curvature/roughness,
  height discontinuities, region-blend continuity, sample dimensions, scale
  divisibility, origin/orientation, and absence of unintended needle-like height
  discontinuity or pits.
- [ ] Validate that terrain simplification and simulator backend construction
      preserve sampled support heights/normals within documented tolerances at
      all wheel, stabilizer, route, approach, recovery, and collision-test
      locations.
- [ ] Detect terrain features narrower than the selected grid can resolve and
  reject, conservatively inflate, or create them as explicit geometry.
- [ ] Prevent visual terrain meshes, textures, or cached simulator backend
      outputs from being queried directly by policy; the adapter exports the
      canonical built height and query measurements through simulator-neutral
      contracts.

## Stability And Policy Checklist

- [ ] Evaluate chassis roll, pitch, clearance, wheel contact/support, and route
  feasibility over the height field rather than authorizing from a 2D polygon
  and nominal material label alone.
- [ ] Evaluate every candidate cleaning base pose using local terrain heights
      and normals at the wheel and stabilizer support locations, including
      unequal foot elevations and approach/deployment paths.
- [ ] Compute the fixed support-polygon and stability-margin measurements using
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
- [ ] Keep structured reason codes and measurements for terrain-driven route,
  approach, parking, stabilizer, mast, skip, recovery, and operator-review
  outcomes.

## Required Profiles And Measurements Checklist

- [ ] Fixed seed: `3-degree` continuous house-to-road fall with a raised house
  datum, coherent footpath/gate/drive joins, a valid route and a stable
  hardstanding cleaning pose.
- [ ] Fixed seed: `12-degree` house-to-road macro grade resolved by a sloped
      garden/drive plus entrance steps and landings; grade materially changes
      the route or cleaning-base result relative to a flat approximation.
- [ ] Fixed seed: `30-degree` house-to-road macro grade with the house on an
  upper plumb-supporting pad and the frontage resolved by explicit terracing,
  retaining geometry and stairs. The scene must preserve a qualified spawn and
  safe retreat or a structured no-safe-access/manual outcome; it must not
  invent a traversable planar ramp.
- [ ] Fixed seed: mildly uneven dry lawn with a valid slow route and at least
      one stable hardstanding cleaning pose.
- [ ] Fixed seed: sloped or cross-sloped lawn where driving may be allowed but
  mast/stabilizer operation is rejected.
- [ ] Fixed seed: root-driven local rise and depression that changes wheel or
  stabilizer support relative to a planar approximation.
- [ ] Fixed seed: uneven gravel/dirt access with bounded roughness and a
  conservative speed/clearance outcome.
- [ ] Fixed seed: cambered or sloped driveway with unequal stabilizer heights
      and a measurable stability decision.
- [ ] Fixed seed: mixed hard/soft transition, narrow firm path, soft verge, and
  at least one pose rejected for partial support on unsuitable ground.
- [ ] Fixed seed: split levels, kerb/step/retaining geometry, and the single
  height map joined to explicit structural geometry without cracks, duplicate
  support or false ramps.
- [ ] Mutation cases adding a second `Terrain`, ground plane, supporting box or
  per-surface terrain body fail with stable reasons before policy execution.
- [ ] Fixed ordinary seeds prove centre-biased signed house offsets within
  `[-1.5 m, +1.5 m]`, exact road/house-pad endpoints, smooth interpolation, and
  physically different repeatable concrete, grass, gravel and dirt relief.
- [ ] Fixed seed: intentionally unresolvable or unsupported terrain feature that
  fails validation with a stable reason instead of being flattened.
- [ ] Produce height, normal, slope/cross-slope, roughness, ground class,
  confidence, traversability, stabilizer suitability, support-point, contact,
  and stability-margin overlays for representative scenes.
- [ ] Produce actual simulator backend road-facing and side-elevation review
      views for the `3`, `12`, and `30-degree` fixed cases, with annotations
      identifying the road, footpath, gate/drive entry, house/foundation,
      threshold and landing datums; frontage fall axis; signed macro grade;
      local grades; structural transitions; route; spawn; and accepted/rejected
      support poses.
- [ ] Compare neutral terrain queries with the simulator backend-built heights,
  collision/contact readings, chassis attitude, wheel support, and
  stabilizer contact under recorded fixed seeds and tolerances.
- [ ] Benchmark height-field resolution and scene complexity against build,
  reset, step, collision-query, render, SDF, and memory cost before selecting
  Scene capability limits.
- [ ] Benchmark the required rigid simulator backend `Terrain` grass profile
      against any proposed simulator backend soft-material profile, recording
      solver/backend, simulation domain, grid/particle resolution,
      timestep/substeps, coupling, build/step cost, memory, determinism, and
      whether the added response changes a stability or authorization result
      enough to justify its cost.
- [ ] Include the smaller timestep, additional substeps, bounded solver domain,
      particle/grid density, and coupling overhead required by the selected
      simulator backend beyond-rigid solver in the performance gate rather than
      comparing only mesh or height-field resolution.

## Definition Of Done

Scene terrain is not finished when varied ground merely renders. A finished
terrain has one simulator backend-backed repeatable collision-bearing scene
height map, explicit non-heightfield structures, surface-specific residential
variation, conservative grass/soft-ground semantics, resolution and
approximation measurements, stability-aware route and base-pose decisions,
simulator backend contact and construction comparisons, fixed failure profiles,
diagnostic layers, and measured performance limits. Any soft-material profile
is simulator backend-backed and separately benchmarked. It does not claim
deformable soil fidelity or physical stability readiness.
