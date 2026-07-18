# M8 Realistic Rendering Pipeline Requirements

Status: Proposed M8 acceptance requirements

## Purpose And Boundary

M8 owns a reproducible, performance-bounded rendering pipeline for generated
residential environments. Scenes must look recognizably like occupied Irish
homes and neighbourhoods rather than collections of flat-colour debug
primitives. The pipeline should provide credible visual variation for human
review and early perception evaluation while keeping meshes and textures as
low-resolution as the measured task permits.

This is a requirement for representative visual fidelity, not a claim of
photorealism, production perception transfer, or calibrated sim-to-real
appearance. Detailed dirt removal, water, streaking, glass contamination, and
physically validated weather remain outside P0.

Genesis separates geometry (`morph`), physical behavior (`material`), and
rendered appearance (`surface`). Its official [surfaces and textures
guide](https://genesis-world.readthedocs.io/en/latest/user_guide/getting_started/surfaces_textures.html)
describes rough, smooth, reflective, glass, metal, water, and emissive surfaces
plus colour and image textures. M8 preserves that separation in a
simulator-neutral scene specification; only the Genesis adapter constructs
Genesis surface and texture objects.

M8 uses the generated OpenUSD delivery boundary from [Decision
0004](../../decisions/0004-aggregate-scene-composition.md). The typed neutral
scene, visual catalog, asset catalog, collision/cleanability truth, and task
oracle remain authoritative. After validation, M8 exports the composed
environment geometry, references, parity-approved instances, selected declared
variants, transforms, material bindings, visibility, render purpose, and
collision/physics declarations to a USD stage plus a sidecar
semantic/prim/runtime mapping. The stage is not hand edited or reverse-imported,
and M8 defines no custom USD schema.

## Asset Acquisition And Distribution

Asset sourcing follows [Decision
0005](../../decisions/0005-m8-cc0-asset-sourcing-and-distribution.md). M8 optimizes
for a small coherent investor-review portfolio rather than a large asset count:
`15-30` model families, `16-24` residential material families, and three
environment-lighting families in the first pack, with a `1 GiB` compressed
derived-pack ceiling.

- Poly Haven is the primary CC0 source for high-quality models, vegetation,
  materials, and HDRIs. Current non-commercial PoC tooling may use its public API
  reasonably to fetch only manifest-selected assets; it must not bulk-mirror the
  catalog.
- ambientCG supplies CC0 residential PBR surface gaps. Individually verified
  CC0 Blendkit/Sketchfab assets or project-authored generic unbranded models may
  fill missing vehicle, bicycle, or prop categories.
- Kenney, Quaternius and comparable deliberately stylized/toy-like low-poly
  packs are not accepted M8 scene assets, regardless of permissive licensing.
  They may appear only in isolated `debug_fixture_only` loader/unit tests and
  cannot be selected by any M8 renderer profile, fixed scene, generated corpus
  or visual-review path.
- An unofficial Hugging Face mirror is not an authoritative source. The project
  publishes its own processed pack as a public Hugging Face dataset and consumes
  only an immutable commit revision with expected hashes and allowlisted paths.
- Derived runtime models use deterministic GLB LODs; foreground textures default
  to at most `1024 px` per dimension and ordinary/distant textures to `512 px` or
  less unless measured visual evidence justifies a catalog exception.
- Each normalized GLB deterministically produces a reusable USD asset layer for
  scene references and any parity-approved instances. Geometry counts, bounds,
  transform, UVs, material slots, LOD identity, and hashes must match; no
  separately authored USD mesh is maintained.
- Tiny fixtures remain checked into Git. Always-on tests do not require network
  access, and the complete pack is fetched only through an explicit command and
  reusable verified cache.

## Neutral Visual Contract Checklist

- [ ] Give every visible asset a stable visual-asset reference, visual variant
  ID, surface-profile reference, render-mesh LOD reference, and provenance
  record independent of its semantic ID and collision representation.
- [ ] Version the visual-asset catalog, texture catalog, surface profiles,
  renderer profiles, environment-lighting profiles, and compatibility rules.
- [ ] Record all seeded visual choices in the ordered scene manifest, including
  mesh variant, LOD, texture set, tint, weathering, wetness, UV transform, and
  material parameter variation.
- [ ] Keep semantic surface class, traversability/traction, interaction role,
  collision geometry, and rendered surface appearance as separate fields.
- [ ] Reject missing assets, unsupported texture channels, invalid UVs,
  incompatible surface/mesh combinations, or unlicensed catalog entries with
  stable reason codes rather than silently substituting unrelated assets.
- [ ] Reject a catalog entry whose source is deliberately stylized, toy-like,
  materially flat or implausibly proportioned for the realistic residential
  scene, including Kenney/Quaternius-style assets. Licensing and recognizability
  alone do not satisfy this gate.
- [ ] Mark any permitted synthetic loader/unit model `debug_fixture_only` and
  prove the scene generator, `ci_fast`, `review`, `perception_eval`, business
  portfolio and `ENV-012` inputs reject it.
- [ ] Preserve semantic IDs and evaluation labels across LOD substitutions,
  batching, atlasing, instancing, and visual-only materialization.
- [ ] Give each visible materialized semantic ID one stable root prim, own every
  emitted child prim, and preserve an unambiguous Genesis entity/subgeometry or
  visual-only locator even when compatible context is batched. Missing/extra or
  orphan prims, stale asset layers, path collisions, changed variant selections,
  or material/visibility disagreement fail before rendering evidence is accepted.
- [ ] Require every model entirely outside the conservative 3D task interaction
  region to use a non-collidable `KINEMATIC_VISUAL` LOD. Static or minor seeded
  visual animation remains outside the region for its full simulation-time
  trajectory and creates no rigid/contact/constraint state.

## Render Mesh And LOD Checklist

- [ ] Use task-recognizable, low-polygon render meshes with coherent silhouette,
  scale, normals, UVs, and attachment/support points for houses, roofs, windows,
  doors, walls, fences, vehicles, vegetation, street furniture, and clutter.
- [ ] Derive low-resolution runtime meshes by decimating or authoring against a
  realistic shape/material target. Preserve believable proportions, major
  construction, silhouette and material regions; do not treat a stylized
  low-poly source as an LOD optimization.
- [ ] Normalize and decimate imported cars, shovels, tyres, benches, bins,
  furniture, tools, toys, and similar clutter through one versioned offline
  process; record source/derived hashes, processing revision, source/output
  triangle counts, scale/origin corrections, and visual review evidence.
- [ ] Enforce the Decision 0005 initial runtime triangle ceilings: rendered-and-
  collidable active-property cars/vans `12k`, bicycles `5k`, large props `3k`,
  small clutter `1k`, and trees/large vegetation `8k`; distant visual-only
  equivalents use `3k/1k/800/300/2k-or-billboard`. These are maxima; use the
  lowest count that passes model, in-scene, and collision-behavior review.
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
  repeated scene data without changing stable semantic identity. Enable native
  USD instances only after importer parity proves subgeometry identity,
  appearance, collision behavior, and cost. Do not claim a Genesis runtime
  memory or draw-cost saving until measured after stage import; USD composition
  efficiency alone is not runtime evidence.
- [ ] Never load the high-detail source mesh at runtime. A potentially reachable
  imported obstacle defaults to one aggressively decimated GLB that is both
  rendered and collidable. Collision remains present because a failed policy
  must be able to hit, tip over, or become stuck on an object it was supposed to
  avoid.
- [ ] Permit a separate still-coarser primitive/convex proxy only when measured
  collision cost or unreliable runtime-mesh behavior justifies it. The visible
  decimated GLB remains, the proxy is reviewable in overlays, and both preserve
  the owning semantic ID.
- [ ] Provably unreachable `KINEMATIC_VISUAL` context has no collision geometry
  or physics entity. Do not infer visual-only status merely from the policy's
  intention to avoid contact; fault and recovery envelopes still count.
- [ ] Validate finite vertices/normals/UVs, non-degenerate visible triangles,
  expected bounds, grounded placement, intended sidedness, and LOD containment
  or deviation tolerances.
- [ ] Measure mesh, entity, draw, build, render, and memory cost by scene and LOD
  profile before setting numeric budgets; store the selected budgets in the
  versioned renderer capability manifest.

## Surface And Texture Catalog Checklist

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
  consistent physical scale and UV orientation across joined surfaces.
- [ ] Treat colour/albedo textures as sRGB data and non-colour maps such as
  roughness, metallic, normal, opacity masks, and similar scalar/vector data as
  linear according to the Genesis texture contract and renderer support.
- [ ] Use only renderer-supported channels for the selected profile; record and
  test intentional fallbacks instead of assuming ray-traced appearance in a
  fast raster profile.
- [ ] Vary bounded colour, roughness, reflectivity, wear, staining, moss,
  dampness/wet appearance, repairs, patching, fading, dirt-like appearance, and
  material age without changing physical or cleanability semantics implicitly.
- [ ] Provide glass profiles spanning clear, reflective, privacy/frosted,
  patterned, tinted, dirty-looking, wet-looking, curtained/blinded, and dark or
  lit interior appearances while keeping pane geometry and cleaning state as
  separate ground truth.
- [ ] Prevent obvious repetition with seeded rotation, offset, tint, compatible
  variant selection, decals, vertex variation, or mesh variation while avoiding
  physically incoherent per-face noise.
- [ ] Store source, author, license, allowed uses, required attribution,
  modification status, and content hash for every mesh, texture, HDRI, or other
  visual asset. Supplied Street View references are not a redistributable
  texture library.

## Lighting, Cameras, And Renderer Profiles Checklist

- [ ] Define a deterministic `ci_fast` profile optimized for headless regression
  and geometry/semantic overlays, using bounded image resolution, inexpensive
  lighting, low asset LODs, and only the surface features its renderer supports.
- [ ] Make `ci_fast` select cheaper LODs and renderer settings from the same
  accepted realistic asset catalog. It must not substitute stylized fixtures
  for vehicles, vegetation, clutter, houses or neighbourhood context.
- [ ] Define a deterministic `review` profile that renders the realistic surface
  catalog, glass, reflection, shadows, environment lighting, and representative
  camera views at a documented quality/cost point.
- [ ] Define a versioned `perception_eval` profile with fixed renderer/backend,
  resolution, camera intrinsics/extrinsics, lighting/weather parameters, texture
  filtering, randomization ranges, and output channels. Results from materially
  different profiles must not be pooled without an explicit evaluation rule.
- [ ] Cover overcast, bright, low winter light, shadowed, wet-looking, dusk-like,
  glare/reflection-heavy, and mixed facade/interior-light conditions within
  bounded P0 rendering—not physical weather simulation.
- [ ] Produce RGB plus required depth, segmentation, normal, semantic-overlay,
  and collision/cleanability-overlay artifacts where the chosen Genesis backend
  supports them; record unsupported outputs explicitly.
- [ ] Keep renderer choice and visual quality independent of
  `DYNAMIC_RIGID`/`STATIC_COLLIDABLE`/`KINEMATIC_VISUAL` interaction roles.
  `surface.vis_mode` or a visual texture never authorizes collision omission.

## Through-Glass Interior Background Checklist

- [ ] Give every review-visible transparent exterior pane a plausible bounded
  interior sightline, except declared conservatory or other deliberate exterior-
  to-exterior glazing. Ordinary glazing must not expose an empty house volume,
  the sky, unrelated context, or the opposite facade.
- [ ] Add storey-aware floors, ceilings, and internal/opposite walls across the
  complete room depth visible to a close-to-pane cleaning-head camera. Use
  actual runtime 3D geometry behind the pane rather than an opaque image pasted
  onto glass or separately reconstructed review art.
- [ ] Provide a bounded seeded catalog covering curtains, at least one hanging
  or ceiling-lamp family, tables, chairs, sofas, shelving/bookcases, radiators,
  and interior plants. The review portfolio exercises all required families
  from the cleaning-head camera distance.
- [ ] Validate positive pane-to-background separation, attachment, scale, depth
  ordering, storey ownership, sidedness, and non-intersection with glass,
  frames, reveals, walls, floors, roofs, and other background members.
- [ ] Keep curtain state, interior light state, and decor selection separate
  from pane geometry, glazing class, exterior cleaning state, cleanable regions,
  collision, approach clearance, route, and task truth.
- [ ] Prove every interior-background member lies outside the conservative
  exterior task interaction region before assigning `KINEMATIC_VISUAL`. Fail
  closed if the separation is not provable; an exterior policy's intention not
  to enter the house is not collision evidence.
- [ ] Record how each renderer/sensor profile treats the background in RGB,
  depth, semantic, instance, normal, and ray outputs. Visual appearance never
  makes a non-physical ray or occlusion result safety-authoritative.
- [ ] Measure the background's entity, triangle, texture-memory, build, first-
  render, steady-render, and peak-memory delta in fixed single- and multi-storey
  scenes before setting profile budgets.
- [ ] Inspect facade-normal, opposing-oblique, robot-height, and cleaning-head
  actual-Genesis views for glass transparency, sightline closure, curtain
  attachment, storey separation, scale, z-fighting, transparency sorting, light
  leaks, repetition, and unintended exterior/task changes.

## Performance And Evidence Checklist

- [ ] Benchmark cold/warm scene build, first render, steady render, simulation
  step, peak memory, mesh/triangle counts, texture memory, entity counts, and
  output resolution for representative active-property and neighbourhood seeds.
- [ ] Compare fast versus review profiles and foreground versus neighbourhood
  LOD/materialization choices without changing task-relevant semantics,
  collision outcomes, or camera ownership labels.
- [ ] Fail a configured performance gate when a scene exceeds its recorded
  asset, texture, entity, memory, or render-time budget instead of degrading
  nondeterministically.
- [ ] Produce contact sheets with overview, facade-normal, oblique, robot,
  cleaning-head, side-access, and backyard views under multiple surface and
  lighting profiles.
- [ ] Produce diagnostic renders for albedo/base colour, roughness or material
  class, normals, depth, semantic IDs, collision roles, LODs, and texture/asset
  provenance where supported or reproducibly composited.
- [ ] Demonstrate deterministic regeneration of visual selections and hashes
  for fixed seeds, allowing only documented renderer-level numerical tolerance.
- [ ] Maintain a review checklist for texture seams, stretching, scale errors,
  z-fighting, floating meshes, broken normals, transparency sorting, glass
  artifacts, repeated tiling, LOD popping, missing surfaces, and light leaks.

## Completion Rule

M8 rendering is not complete when one hero scene looks attractive. Completion
requires a versioned neutral visual contract, a licensed and traceable asset
catalog, low-cost realistic mesh and surface coverage across the required scene
families, deterministic fast/review/perception profiles, performance evidence,
diagnostic overlays, and fixed-seed review artifacts. Quality thresholds and
asset budgets must follow the fixed representative-scene
build/render/memory benchmarks and remain explicit in the renderer capability
manifest.
