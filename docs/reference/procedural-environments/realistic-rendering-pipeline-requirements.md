# Realistic rendering checklist

This is background: a research checklist, not a requirement. The
requirement derived from it is in the owning scene feature's
`requirements.md`, and a term it uses is defined in
[the glossary](../../glossary.md).

## Purpose And Scope

The scene owns a reproducible, performance-bounded rendering process for
generated residential scenes. Scenes must look recognizably like occupied Irish
homes and neighbourhoods rather than collections of flat-colour debug
primitives. The renderer should provide credible visual variation for human
review and early perception evaluation while keeping meshes and textures as
low-resolution as the measured task permits.

This is a requirement for representative visual fidelity, not a claim of
photorealism, production perception transfer, or calibrated sim-to-real
appearance. Detailed dirt removal, water, streaking, glass contamination, and
physically validated weather remain outside P0.

simulator backend separates geometry (`morph`), physical behavior (`material`),
and rendered appearance (`surface`). Its official
[surfaces and textures guide](https://genesis-world.readthedocs.io/en/latest/user_guide/getting_started/surfaces_textures.html)
describes rough, smooth, reflective, glass, metal, water, and emissive material
appearances plus colour and image textures. The scene preserves that separation
in a simulator-neutral scene specification; only the simulator backend adapter
constructs the simulator backend's rendered appearances and texture resources.

The scene uses the generated OpenUSD delivery interface from
[scene ADR 01](../../simulation/scene/ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets).
The typed neutral scene, visual catalog, asset catalog, collision/cleanability
truth, and task oracle truth remain authoritative. After validation, Scene
exports the composed scene geometry, references, parity-approved instances,
selected declared variants, transforms, material bindings, visibility, render
purpose, and collision/physics declarations to an OpenUSD stage plus a sidecar
semantic/prim/runtime mapping. The OpenUSD stage is not hand edited or
reverse-imported, and The scene defines no custom USD schema.

## Asset Acquisition And Distribution

Asset sourcing follows
[imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2).
The scene optimizes for a small coherent investor-review portfolio rather than a
large asset count: `15-30` mesh families, `16-24` residential material families,
and three scene-lighting families in the first pack, with a `1 GiB` compressed
derived-pack ceiling.

- Poly Haven is the primary CC0 source for high-quality 3D assets, vegetation,
  materials, and HDRIs. Current non-commercial PoC tooling may use its public
  API reasonably to fetch only manifest-selected assets; it must not bulk-mirror
  the catalog.
- ambientCG supplies CC0 residential PBR material gaps. Individually verified
  CC0 Blendkit/Sketchfab assets or project-authored generic unbranded 3D assets
  may fill missing vehicle, bicycle, or prop categories.
- Kenney, Quaternius and comparable deliberately stylized/toy-like low-poly
  packs are not accepted scene assets, regardless of permissive licensing. They
  may appear only in isolated `debug_fixture_only` loader/unit tests and cannot
  be selected by any scene renderer profile, fixed scene, generated corpus or
  visual-review path.
- An unofficial asset mirror is not an authoritative source. The project
  publishes its own processed pack to private R2 content-addressed keys and
  consumes only Git-tracked lock manifests with expected hashes and allowlisted
  logical paths.
- Derived runtime meshes use fixed GLB LODs; foreground textures default
  to at most `1024 px` per dimension and ordinary/distant textures to `512 px`
  or less unless a measured visual review justifies a catalog exception.
- Each decimated GLB produces a reusable USD asset layer, the same way every
  time, for scene references and any parity-approved instances. Geometry counts,
  bounds, transform, UVs, material slots, LOD identity, and hashes must match;
  no separately authored USD mesh is maintained.
- Tiny fixtures remain checked into Git. Always-on tests do not require network
  access, and the complete pack is fetched only through an explicit invocation
  and reusable verified cache.

## Neutral Visual Contract Checklist

- [ ] Give every visible asset a stable visual-asset reference, visual variant
      ID, surface-profile reference, render-mesh LOD reference, and
      where it came from, independent of its semantic ID and collision
      representation.
- [ ] Version the visual-asset catalog, texture catalog, appearance profiles,
  renderer profiles, environment-lighting profiles, and compatibility rules.
- [ ] Write every seeded visual choice into the ordered scene manifest,
  including mesh variant, LOD, texture set, tint, weathering, wetness, UV
  transform, and material parameter variation.
- [ ] Keep the semantic material class, traversability/traction, interaction
  role, collision geometry, and rendered appearance as separate fields.
- [ ] Reject missing assets, unsupported texture channels, invalid UVs,
  incompatible material/mesh combinations, or unlicensed catalog entries with
  stable reason codes rather than silently substituting unrelated assets.
- [ ] Reject a catalog entry whose source is deliberately stylized, toy-like,
  materially flat or implausibly proportioned for the realistic residential
  scene, including Kenney/Quaternius-style assets. Licensing and recognizability
  alone do not satisfy this gate.
- [ ] Mark any permitted synthetic loader/unit asset `debug_fixture_only` and
  prove the scene generator, `ci_fast`, `review`, `perception_eval`, business
  portfolio and `ENV-012` inputs reject it.
- [ ] Preserve semantic IDs and evaluation labels across LOD substitutions,
  batching, atlasing, instancing, and visual-only copying.
- [ ] Give each visible emitted semantic ID one stable root prim, own every
      emitted child prim, and preserve an unambiguous simulator backend
      entity/subgeometry or visual-only locator even when compatible context is
      batched. Missing/extra or orphan prims, stale asset layers, path
      collisions, changed variant selections, or material/visibility
      disagreement fail before a rendering review is accepted.
- [ ] Require every asset entirely outside the conservative 3D task interaction
  region to use a non-collidable `KINEMATIC_VISUAL` LOD. Static or minor seeded
  visual animation remains outside the region for its full simulation-time
  trajectory and creates no rigid, contact, or constraint participation.

## Render Mesh And LOD Checklist

- [ ] Use task-recognizable, low-polygon render meshes with coherent silhouette,
  scale, normals, UVs, and attachment/support points for houses, roofs, windows,
  doors, walls, fences, vehicles, vegetation, street furniture, and clutter.
- [ ] Derive low-resolution runtime meshes by decimating or authoring against a
  realistic shape/material target. Preserve believable proportions, major
  construction, silhouette and material regions; do not treat a stylized
  low-poly source as an LOD optimization.
- [ ] Scale, recentre, and decimate imported cars, shovels, tyres, benches,
  bins, furniture, tools, toys, and similar clutter through one versioned
  offline process; write source/derived hashes, processing revision,
  source/output triangle counts, scale/origin corrections, and visual review
  notes.
- [ ] Enforce the
      [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2)
      initial runtime triangle ceilings: rendered-and- collidable
      active-property cars/vans `12k`, bicycles `5k`, large props `3k`, small
      clutter `1k`, and trees/large vegetation `8k`; distant visual-only
      equivalents use `3k/1k/800/300/2k-or-billboard`. These are maxima; use the
      lowest count that passes asset, in-scene, and collision-behavior review.
- [ ] Define asset-specific LOD chains or equivalent simplification rules for
  foreground/task geometry, active-property context, adjacent lots, and distant
  neighbourhood context; do not impose one polygon budget on every asset type.
- [ ] Permit hierarchical LOD, merged context meshes, instancing, impostors, or
  billboards for provably unreachable distant context when measured to reduce
  cost without breaking required camera views, occlusion labels, or semantic
  mappings.
- [ ] Keep geometry whose silhouette, depth, occlusion, collision, cleaning
  topology, or approach clearance matters as explicit geometry. Normal maps
  may replace only sub-clearance visual detail.
- [ ] Use USD references and declared variant selections where they reduce
      repeated scene data without changing stable semantic identity. Enable
      native USD instances only after importer parity proves subgeometry
      identity, appearance, collision behavior, and cost. Do not claim a
      simulator backend runtime memory or draw-cost saving until measured after
      OpenUSD stage import; USD composition efficiency alone is not a runtime
      measurement.
- [ ] Never load the high-detail source mesh at runtime. A potentially reachable
      imported obstacle defaults to one aggressively decimated GLB that is both
      rendered and collidable. Collision remains present because a failed policy
      must be able to hit, tip over, or become stuck on a scene object it was
      supposed to avoid.
- [ ] Permit a separate still-coarser primitive/convex proxy only when measured
  collision cost or unreliable runtime-mesh behavior justifies it. The visible
  decimated GLB remains, the proxy is reviewable in the diagnostic views, and
  both preserve the owning semantic ID.
- [ ] Provably unreachable `KINEMATIC_VISUAL` context has no collision geometry
  or physics entity. Do not infer visual-only status merely from the policy's
  intention to avoid contact; fault and recovery envelopes still count.
- [ ] Validate finite vertices/normals/UVs, non-degenerate visible triangles,
  expected bounds, grounded placement, intended sidedness, and LOD containment
  or deviation tolerances.
- [ ] Measure mesh, entity, draw, build, render, and memory cost by scene and
      LOD profile before setting numeric budgets; store the selected budgets in
      the versioned renderer capability manifest.

## Appearance And Texture Catalog Checklist

- [ ] Cover residential ground appearances including concrete, tarmac, natural
  and manufactured stone, paving, compact and loose gravel, dirt, mud-risk
  ground, grass, planted soil, timber decking, drains, kerbs, and painted edges.
- [ ] Cover building appearances including brick, render, pebble-dash, stone,
  painted masonry, timber, roof slate/tile, flashing, gutters/downpipes, metals,
  plastics, seals, glass, and painted or weathered window/door frames.
- [ ] Cover vegetation, vehicles, bins, pots, furniture, tools, toys, hoses,
  cables, utilities, street furniture, and other catalog clutter with coherent
  material assignments rather than random colours.
- [ ] Supply low-resolution, tileable texture sets where appropriate, with
  consistent physical scale and UV orientation across joined mesh surfaces.
- [ ] Treat colour/albedo textures as sRGB data and non-colour maps such as
      roughness, metallic, normal, opacity masks, and similar scalar/vector data
      as linear according to the simulator backend texture contract and renderer
      support.
- [ ] Use only renderer-supported channels for the selected profile; document
  and test intentional fallbacks instead of assuming ray-traced appearance in a
  fast raster profile.
- [ ] Vary bounded colour, roughness, reflectivity, wear, staining, moss,
  dampness/wet appearance, repairs, patching, fading, dirt-like appearance, and
  material age without changing physical or cleanability semantics implicitly.
- [ ] Provide glass profiles spanning clear, reflective, privacy/frosted,
  patterned, tinted, dirty-looking, wet-looking, curtained/blinded, and dark or
  lit interior appearances while keeping pane geometry and cleaning condition
  as separate ground truth.
- [ ] Prevent obvious repetition with seeded rotation, offset, tint, compatible
  variant selection, decals, vertex variation, or mesh variation while avoiding
  physically incoherent per-face noise.
- [ ] Store source, author, license, allowed uses, required attribution,
  modification status, and content hash for every mesh, texture, HDRI, or other
  visual asset. Supplied Street View references are not a redistributable
  texture library.

## Lighting, Cameras, And Renderer Profiles Checklist

- [ ] Define a fixed `ci_fast` profile optimized for headless regression and
      geometry/semantic layers, using bounded image resolution, inexpensive
      lighting, low asset LODs, and only the appearance features its renderer
      supports.
- [ ] Make `ci_fast` select cheaper LODs and renderer settings from the same
  accepted realistic asset catalog. It must not substitute stylized fixtures
  for vehicles, vegetation, clutter, houses or neighbourhood context.
- [ ] Define a fixed `review` profile that renders the realistic appearance
  catalog, glass, reflection, shadows, scene lighting, and representative
  camera views at a documented quality/cost point.
- [ ] Define a versioned `perception_eval` profile with fixed renderer/backend,
  resolution, camera intrinsics/extrinsics, lighting/weather parameters, texture
  filtering, randomization ranges, and output channels. Results from materially
  different profiles must not be pooled without an explicit evaluation rule.
- [ ] Cover overcast, bright, low winter light, shadowed, wet-looking,
  dusk-like, glare/reflection-heavy, and mixed front-elevation/interior-light
  conditions within bounded P0 rendering—not physical weather simulation.
- [ ] Produce RGB plus the required depth, segmentation, normal,
      semantic-overlay, and collision/cleanability-overlay images where the
      chosen simulator backend supports them; list unsupported outputs
      explicitly.
- [ ] Keep renderer choice and visual quality independent of
  `DYNAMIC_RIGID`/`STATIC_COLLIDABLE`/`KINEMATIC_VISUAL` interaction roles.
  `surface.vis_mode` or a visual texture never authorizes collision omission.

## Performance And Measurement Checklist

- [ ] Benchmark cold/warm scene build, first render, steady render, simulation
  step, peak memory, mesh/triangle counts, texture memory, entity counts, and
  output resolution for representative active-property and neighbourhood seeds.
- [ ] Compare fast versus review profiles and foreground versus neighbourhood
  LOD and copying choices without changing task-relevant semantics,
  collision outcomes, or camera ownership labels.
- [ ] Fail a configured performance gate when a scene exceeds its recorded
  asset, texture, entity, memory, or render-time budget instead of degrading
  nondeterministically.
- [ ] Produce contact sheets with overview, facade-normal, oblique, robot,
  cleaning-head, side-access, and backyard views under multiple appearance and
  lighting profiles.
- [ ] Produce diagnostic renders for albedo/base colour, roughness or material
      class, normals, depth, semantic IDs, collision roles, LODs, and where each
      texture and asset came from, where supported or reproducibly composited.
- [ ] Demonstrate repeatable regeneration of visual selections and hashes
  for fixed seeds, allowing only documented renderer-level numerical tolerance.
- [ ] Maintain a review checklist for texture seams, stretching, scale errors,
  z-fighting, floating meshes, broken normals, transparency sorting, glass
  defects, repeated tiling, LOD popping, missing mesh faces, and light leaks.

## Definition Of Done

Scene rendering is not finished when one hero scene looks attractive. A finished
renderer has a versioned neutral visual contract, a licensed and traceable asset
catalog, low-cost realistic meshes and appearances across the required scene
families, fixed fast/review/perception profiles, performance measurements,
diagnostic layers, and fixed-seed review notes. Quality thresholds and
asset budgets must follow the fixed representative-scene
build/render/memory benchmarks and remain explicit in the renderer capability
manifest.
