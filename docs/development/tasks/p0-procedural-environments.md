# Agent Task: Procedural Residential Environment Generation

Status: Partially implemented; not accepted
Owner: Maksym Riabov
Branch: `feature/p0-procedural-environments`
Base: `origin/main`

## Outcome

A deterministic generator produces diverse, coherent residential work sites
as simulator-neutral scene specifications, validates their geometry and
semantic ground truth, materializes their actual three-dimensional runtime
geometry in Genesis, and writes reproducible manifests plus camera-rendered
visual review evidence from that same runtime geometry.

The delivered environments must exercise the conditions found around actual
houses rather than assuming an empty concrete plane. Across the acceptance
suite they include house fronts, front gardens, lawns, mature trees and other
vegetation, nearby cars, surrounding buildings and neighbourhoods, walls, side
entrances, rear extensions, rear or neighbouring houses, doors, windows,
clutter, elevation changes, irregular ground, steps or stairs, garden
surroundings, and stone/concrete/dirt plus other mixed ground materials.

Implementation progress is tracked separately in the
[M8 implementation tracker](./m8-implementation-tracker.md). That tracker
contains the code audit, four bounded foundation batches, dependency-ordered
3D object batches, and executable acceptance criteria, but does not redefine
this task's scope or acceptance criteria. Prototype scene generation, schematic
review images, Genesis materialization, and green tests do not by themselves
close this task.

## Source Requirements

- Product requirement:
  [P0 software-only policy acceptance](../../product/prd.md#p0-software-only-policy-acceptance)
  and
  [market and site assumptions](../../product/prd.md#7-market-and-site-assumptions).
- Implementation milestone:
  [Milestone 8](../../software/implementation-plan.md#milestone-8-procedural-residential-environment-generation).
- Owning architecture:
  [P0 procedural residential environment generation](../../software/simulation/architecture.md#51-p0-procedural-residential-environment-generation).
- Related decisions:
  [hardware-definition ADR 01](../../simulation/hardware-definition/ADR.md#01-the-robot-is-described-in-urdf),
  [navigation ADR 01](../../policy/features/navigation/ADR.md#01-job-site-geometry-is-in-a-named-local-xy-metre-frame),
  and
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-compose-from-aggregates-region-trees-and-asset-leaves).
- Asset acquisition/distribution decision:
  [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2).
- Real-world research input:
  [Dublin residential frontage references](../../research/procedural-environments/dublin-residential-frontages/README.md).
- Real-world research input:
  [Tralee residential frontage references](../../research/procedural-environments/tralee-residential-frontages/README.md).
- Real-world O9 research input:
  [Dublin residential street references](../../research/procedural-environments/dublin-residential-streets/README.md).
- Real-world O9 research input:
  [Tralee residential street references](../../research/procedural-environments/tralee-residential-streets/README.md).
- Owner-declared research input:
  [Backyard procedural requirements](../../research/procedural-environments/backyard-requirements.md);
  no images supplied.
- Genesis implementation research:
  [Visual-only neighbourhood context](../../research/procedural-environments/genesis-visual-only-context.md),
  based on upstream discussion #2517, merged PR #2522, and the pinned package
  API.
- OpenUSD implementation boundary:
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-compose-from-aggregates-region-trees-and-asset-leaves),
  the official [OpenUSD introduction](https://openusd.org/dev/intro.html), and
  the official
  [Genesis USD import contract](https://genesis-world.readthedocs.io/en/latest/user_guide/assets/usd_import.html).
- Owner-declared research input:
  [Procedural window configuration requirements](../../research/procedural-environments/window-configuration-requirements.md).
- Rendering research input:
  [M8 realistic rendering pipeline requirements](../../research/procedural-environments/realistic-rendering-pipeline-requirements.md),
  based on the official Genesis surfaces/textures contract and the pinned
  adapter boundary.
- Genesis terrain research and owner priority:
  [M8 terrain and ground-stability requirements](../../research/procedural-environments/terrain-and-stability-requirements.md),
  based on the official height-field and beyond-rigid-bodies guides plus pinned
  package compatibility.

## Dependencies

- M3 supplies the isolated Genesis adapter, reset/step ownership, simulation
  time, stable semantic identifiers, and headless CI strategy. Its reopened
  [`M3-R1`](./p0-genesis-robot-mobility.md) complete-model, wheel-motion,
  articulation, compliant-brush, runtime, and downstream-rerun gates must pass
  through `R6` before M8 can accept motion-dependent spawn, route, retreat, or
  task-execution evidence and before `M8-FINAL`.
- M6 supplies stable job, window, and pane identities.
- M7 supplies the immutable local site frame, semantic stay/no-go regions,
  approach poses, boundary buffers, and deterministic navigation contracts.
  Its fake-environment reference does not prove a Genesis route is executable;
  that evidence depends on the M3 remediation and M7 Genesis rerun.

## Business Outcome And Metric Ownership

M8 qualifies the simulated sites on which the business and research questions
will be asked. It does not pass merely by placing every requested object in a
render. Each accepted scene must provide an executable task oracle that lets
later milestones measure:

- percentage of eligible and required panes completed;
- eligible panes left unfinished or requiring a second pass;
- falls, unsafe-support authorization, glass/frame/property contact, and other
  protected-object failures;
- performance across declared terrain and access strata;
- autonomous travel share and human intervention count;
- hose-connected versus tank-reserve completion and water-exhaustion outcomes;
- proposal/action latency and simulated job completion time; and
- skip/manual outcomes whose denominators remain distinct from autonomous
  failures.

The PRD owns these product-facing requirements under `ENV-001` through
`ENV-013`. M8 supplies deterministic inputs, ground truth, expected outcomes,
and disjoint development, validation, future-qualification, and challenge
reservations. M21 executes development/validation reliability cycles; M22 uses
a separately sealed suite for the final 90% policy qualification and reports
the result.

M8 also owns the `ENV-012` synthesis corpus: exactly 1,000 preregistered seeds
must produce 1,000 valid, materially distinct residential environments. This is
an environment-generator breadth requirement, not a policy qualification
population and not a claim that an agent manually reviews every image. The
corpus remains disjoint from the smaller validation, future-qualification, and
challenge populations.

## In Scope

- Versioned scene, generator, and asset-catalog schemas.
- Deterministic seeded selection and constrained placement.
- Residential building, lot, terrain, access, tree/vegetation, vehicle,
  neighbourhood-context, and clutter composition.
- Procedural house/window/garden aggregates, rooted ownership and region trees,
  bounded aggregate-local relationships, and imported asset leaves compiled to
  one flat immutable scene through a shared geometry contract.
- Deterministic one-way compilation of that validated scene into a generated
  OpenUSD environment stage plus a versioned sidecar mapping stable semantic
  IDs, geometry/material/asset digests, interaction roles, and source ownership
  to USD prim paths and Genesis entity-or-visual outcomes.
- A shared imported-asset preparation path for cars, shovels, tyres, benches,
  tools, toys, furniture, and similar clutter: normalized and decimated
  render meshes, centrally derived bounds, provenance/hashes, and optional
  generic coarse collision proxies selected by interaction role.
- A selective CC0 source pack for the non-commercial M8 PoC: Poly Haven as the
  primary model/material/HDRI source, ambientCG for residential PBR surfaces,
  individually verified CC0 gap assets or project-authored generic models, and
  a small private project-owned R2 pack pinned by content-addressed Git lock
  manifests and hashes for convenient reproducible fetching.
- Deterministically derived reusable USD asset layers for the selected
  normalized/decimated GLB meshes. Bounds, transforms, topology counts, UVs,
  material slots, and source/derived hashes must agree; the USD layer is not a
  separately authored model.
- A parameterized front/side/rear garden region grammar supporting independent
  variation of region counts, shapes, adjacency, nesting, connectivity,
  elevations, surfaces, structures, vegetation, and contents.
- A compositional window-assembly grammar supporting varied opening shapes,
  frame/pane graphs, operating styles, reveals/projections, glazing treatments,
  states, obstructions, elevations, and multi-plane assemblies.
- A performance-bounded realistic rendering pipeline covering low-resolution
  render meshes and LODs, UVs, surfaces/textures, glass, lighting, deterministic
  renderer profiles, asset provenance, diagnostic overlays, and visual
  performance evidence.
- Exactly one deterministic scene-wide collision-bearing height map and one
  native Genesis `Terrain`, with all ordinary ground represented as
  surface/material regions rather than separate terrain entities, planes, or
  supporting boxes. House, front/side/rear garden region trees and placed
  objects compose on top. The default road/house surface uses the bounded
  centre-biased signed offset, quintic interpolation and surface-specific relief
  owned by `ENV-013`, alongside explicit structural ground geometry,
  conservative grass/ soft-ground semantics, terrain queries, stability
  evidence, and Genesis materialization comparisons.
- A bounded Genesis beyond-rigid-ground evaluation comparing the required rigid
  terrain baseline with a supported localized soft-body composition across
  compatibility, coupling, stability outcomes, determinism, timestep/substeps,
  solver resolution/domain, memory, and build/step cost; no custom terrain or
  deformation solver.
- Semantic ground truth, task geometry, protected-object labels, and stable
  identifiers.
- Qualified robot spawn candidates and one deterministic default spawn per
  accepted scene, bound to the robot description and reset configuration.
- Scene validation before Genesis materialization.
- Genesis materialization, representative rendering, and reset/step smoke
  scenarios.
- Actual 3D model review in which Genesis cameras render the same runtime
  geometry used by the scene. Bounds projections, diagrams, SVGs, plotting
  output, or separately reconstructed illustration geometry remain debug-only
  and cannot approve a model or scene.
- Fixed regression seeds, deterministic evaluation seeds, coverage reports,
  manifests, and review contact sheets.

## Out Of Scope

- Photorealistic perception-transfer claims or a production-grade visual asset
  library; M8 still requires licensed, traceable, performance-bounded assets
  sufficient for its realistic rendering profiles.
- OpenUSD as the canonical procedural, business, task-oracle, policy, terrain,
  or robot-description model; hand-edited generated stages; reverse-importing
  USD into generator truth; custom M8 USD schemas; or requiring every component
  author to maintain parallel typed and USD representations. USD is only the
  generated compiled 3D environment delivery format defined by
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-compose-from-aggregates-region-trees-and-asset-leaves).
- Procedural city generation beyond the bounded neighbourhood context required
  to establish adjacent properties, streets, footpaths, ordinary street
  infrastructure, occlusion, exits, and site boundaries.
- Detailed vegetation deformation, mud, soil mechanics, puddles, rainfall,
  fluid flow, dirt removal, or streak simulation.
- Physical terrain calibration, CAD parity, HIL, firmware, or sim-to-real
  validation.
- A learned scene generator or model-dependent safety authorization.

## Contracts And Invariants

- The canonical generator output is a simulator-neutral immutable scene
  specification. Genesis APIs and Genesis-local indexes remain confined to
  `src/robot_cleaner/simulation/genesis/`.
- `pxr` APIs remain confined to the OpenUSD exporter/validator and Genesis
  adapter boundary. Generator, policy, job, navigation, runtime, and evaluator
  contracts consume the neutral manifest or authorized observations, never USD
  prim objects.
- Generated USD stages are one-way, reproducible build artifacts. Stable prim
  paths derive reversibly from semantic IDs; a canonical resolved-stage
  inventory and sidecar digest cover prim types, transforms, references,
  geometry/assets, selected variants, materials, visibility, render purpose,
  collision/physics declarations, and interaction mapping independently of
  incidental USDC binary metadata.
- Every materialized-geometry semantic ID owns one stable root prim and its
  visual/collision/member children; every emitted geometry prim has exactly one
  semantic owner. Non-geometric region, task, spawn, route, and evidence IDs do
  not receive dummy prims. Batching may map several semantic roots into one
  Genesis entity only when the sidecar preserves an unambiguous per-root
  subgeometry/runtime locator.
- Missing/extra prims, path collisions, stale references, unsupported features,
  sidecar disagreement, or neutral/USD/Genesis transform, bounds, material,
  visibility, identity, and interaction-role mismatch fail before policy use.
- USD does not replace URDF/Xacro robot loading, neutral height-field truth,
  native `gs.morphs.Terrain`, or supported Genesis non-rigid-body composition.
  The Genesis adapter proves these paths share one coherent site frame and do
  not duplicate or disconnect geometry.
- Every generated object declares `DYNAMIC_RIGID`, `STATIC_COLLIDABLE`, or
  `KINEMATIC_VISUAL`. The neutral contract does not expose Genesis classes.
- The scene owns a conservative 3D task interaction region containing site/
  boundary uncertainty, chassis, stabilizer, mast/head/hose, fault, recovery,
  manual-transit, collision/contact/support, and registered sensor-physics
  envelopes. Geometry entirely outside it must be `KINEMATIC_VISUAL`; geometry
  touching or inside it must be collidable/dynamic. Boundary-spanning geometry
  is partitioned or remains collidable.
- Visual-only objects preserve render and semantic/evaluation identity but
  cannot provide physics collision/contact evidence. Genesis raycaster
  inclusion is explicit and tested rather than assumed.
- External visual context may be static or use seeded simulation-time kinematic/
  renderer animation only while its full visual swept volume stays outside the
  task interaction region. It contributes no rigid dynamics, support, contact,
  collision, or constraints; a trajectory that touches the region is promoted to
  a collidable scenario object before motion.
- The site frame follows
  [navigation ADR 01](../../policy/features/navigation/ADR.md#01-job-site-geometry-is-in-a-named-local-xy-metre-frame):
  right-handed local Cartesian metres, `+X` east, `+Y` north, `+Z` up. Every
  geometry record names its frame.
- Every scene records its seed, generator revision, asset-catalog revision,
  difficulty parameters, and ordered generation decisions.
- Every scene records its visual-catalog, surface/texture-catalog, renderer,
  lighting, camera, and LOD profile revisions plus every seeded visual choice.
  Visual appearance remains independent of collision, physical material,
  traversability, and cleanability ground truth.
- Every accepted review image that makes a 3D quality claim is rendered from the
  actual Genesis runtime entities. A diagnostic pass may override materials but
  may not replace the runtime mesh with bounds, rectangles, or independently
  authored illustration geometry.
- Stable semantic identifiers must not depend on Genesis entity ordering.
- Semantic kinds do not author bounds or select generic geometry algorithms.
  Bounds, occupancy, compound extents, and spatial indexes derive centrally from
  compiled geometry and transforms. Imported asset leaves use data manifests
  rather than component-specific bounds or materialization code.
- Reachable or protected imported clutter defaults to an aggressively decimated
  runtime mesh that both renders and collides; an optional still-coarser proxy
  from the shared geometry vocabulary requires measured need. Provably
  unreachable context may omit physics geometry. High-detail source collision
  and asset-specific proxy code are not required.
- Imported high-detail source meshes never reach Genesis. A collidable import
  defaults to one aggressively decimated runtime mesh that both renders and
  collides so policy failures remain observable; a separate bounded-complexity
  proxy is optional only after measured need. `KINEMATIC_VISUAL` imports have no
  proxy, contact, constraint, or rigid physics state.
- Randomness comes from an explicitly passed seeded generator. Module-global
  randomness, wall-clock time, and iteration-order accidents are forbidden.
- Buildings, doors, windows, panes, paths, steps, walls, fences, gates,
  vehicles, trees/vegetation, clutter, terrain regions, neighbourhood roads and
  footpaths, adjacent properties, street infrastructure, obstacles, and
  spawn/base/approach poses expose semantic ground truth suitable for
  deterministic validation and later provider evaluation.
- Every accepted scene has at least one qualified robot spawn candidate and
  names one deterministic default. Each candidate records a stable semantic ID;
  `T_site_chassis` as XYZ metres plus a normalized XYZW quaternion; the
  robot-description revision; zero initial linear/angular base velocity; and
  initial mast, joint and stabilizer values keyed by stable actuator IDs in
  declared SI units plus the operating mode used for qualification. Validation
  uses the complete reset-state robot geometry and rejects unintended
  penetration/contact, inadequate intended wheel/support contact or stability,
  task-region/site-boundary escape, and missing profile-required route or
  retreat. A spawn is not a cleaning-base pose: exception scenes may have no
  valid cleaning base but still require a safe reset location.
- Window opening, frame, cell/pane, operable-member, sill/reveal, and
  obstruction identities remain stable and separate. Every cleanable pane has
  exact local geometry, a site transform, outward normal, approach vector,
  ownership, and cleanability state.
- Terrain is a height-aware surface, not an assumed flat plane. Slopes,
  cross-slopes, terraces, steps, stairs, kerbs, and irregular patches must
  preserve explicit elevation and surface semantics.
- Terrain exposes deterministic height, normal, slope/cross-slope, roughness,
  surface ownership, confidence, and support-suitability queries at robot wheel
  and stabilizer scale. Render appearance and nominal material labels cannot
  authorize ground support or mast operation.
- Placement constraints prevent unintended intersections, floating or
  unsupported objects, inaccessible required entrances, panes outside their
  owning facades, disconnected required routes, and objects outside their lot
  or configured context bounds.
- Garden/site layout is represented as typed regions and relationships, not a
  finite enum of complete layouts. Existing primitives can be recombined into
  new valid arrangements without adding a new whole-site template.
- The versioned generator capability manifest records supported region types,
  relationship types, count/complexity bounds, geometry restrictions,
  material catalog, and explicitly unsupported combinations.
- The generator may intentionally produce blocked routes, unreachable panes,
  occlusions, and hazards only when they are labeled as scenario decisions and
  the scene still satisfies its declared task profile.
- The active customer property, its allowed work region, public roads and
  footpaths, neighbouring lots, and non-target buildings remain distinct
  semantic entities. Surrounding neighbourhood generation cannot expand
  autonomous authority outside the validated site boundary.
- Semantic ground truth is evaluation input, not command authority. Boundary,
  collision, stability, and runtime safety gates remain deterministic owners
  of execution decisions.

## Required Coverage Catalog

The fixed acceptance suite must collectively cover at least:

- House fronts/facades with varied widths, setbacks, storeys, roofline
  context, door placement, window counts, pane layouts, recesses, sills,
  frames, downpipes, vents, lights, and facade projections.
- At-grade, raised-ground-floor, lower-ground/basement, and split-level
  frontages with entrance stairs, landings, retaining edges, lightwell/lower
  strips, bay windows, porches/canopies, and zero or shallow setbacks.
- Detached/semi-detached and bungalow lots with deep setbacks, side and dual
  drives, curved/decorative walls, conservatory or glazed extensions, picket
  fences, dense topiary, mature-tree enclosure, and overhead utilities.
- Front gardens and lawns with planted beds, shrubs or low vegetation, pots,
  soil, edging, mature and young trees, canopy/branch clearance, protected root
  areas, and mixed maintained/irregular areas.
- Front, side, and rear gardens with variable subdivision and arrangements of
  patios, decks, sheds, greenhouses, conservatories, pergolas, raised beds,
  retaining walls, hedges, clotheslines, compost/storage areas, and pond or
  other water-feature exclusion regions.
- Backyard/rear-garden access, retreat, mixed ground, rear facade/extension
  glazing, outbuildings, overhead hazards, utilities, dense clutter, and
  protected-object coverage defined by the owner-declared checklist.
- Driveways, paths, patios, natural or manufactured stone, paving, concrete,
  tarmac, compact gravel, loose gravel, dirt, mud-risk areas, grass, and
  planted/soil no-go areas.
- Flat ground, longitudinal and cross slopes, local undulation, kerbs,
  retaining levels, steps, stairs, and transitions between surfaces.
- Walls, fences, gates, narrow side entrances/passages, corners, protrusions,
  and attached-mast clearance constraints.
- Rear extensions, rear work areas, neighbouring/rear houses, boundary
  context, and occlusion created by surrounding structures.
- Bounded neighbourhoods containing adjacent lots and houses, frontages,
  streets, footpaths, verges, kerbs, driveways, parked vehicles, walls/fences,
  utility poles, streetlights, signs, drains, and ordinary street context.
- Parked cars at varied distances from drive paths, stabilizer zones,
  facades, and mast swept volumes.
- Residential clutter including garden furniture, hoses, cables, tools,
  toys, storage items, debris, drains, and movable pots, with density and
  placement controlled by the scenario profile. Vans and wheelie bins are
  optional development families and do not count toward P0 acceptance coverage.
- Reachable and unreachable windows, valid and obstructed approach poses,
  stabilizer exclusions, protected objects, and a safe in-region completion
  pose.

This catalog is a minimum rather than a closed list. Implementation should add
other ordinary residential elements when they materially affect navigation,
visibility, positioning, stabilization, mast motion, cleaning access, or scene
credibility.

## Acceptance Scenarios

### Scenario: Reproducible occupied residential site

- Given: a fixed seed, generator revision, asset catalog, and nominal
  residential difficulty profile.
- When: the generator runs twice and each result is materialized in Genesis.
- Then: both runs produce the same ordered scene manifest, stable semantic
  identifiers, ground-truth geometry, task definition, resolved-USD stage
  inventory and sidecar digests, and Genesis-observable initial state within
  documented numerical tolerances.

### Scenario: Neutral-to-USD-to-Genesis parity

- Given: fixed nested-transform, architectural, imported-asset,
  mixed-interaction-role, and neighbourhood fixtures plus their validated
  neutral manifests.
- When: M8 exports each OpenUSD stage, resolves its canonical inventory, loads
  supported content into Genesis, and assembles native terrain and the URDF
  robot.
- Then: every materialized geometry ID owns exactly one semantic root prim and
  all emitted child prims have an owner; each root has an unambiguous Genesis
  entity/subgeometry or visual-only locator even when batching is used;
  transforms, bounds, geometry/asset digests, materials, visibility, collision
  behavior, and rendered identity agree within declared tolerances; visual-only
  objects have no rigid/contact/constraint state; native terrain and robot
  geometry are neither duplicated nor disjoint.
  Removing or adding a prim, colliding a path, changing an asset reference,
  dropping a material/collision purpose, or changing the sidecar fails with a
  structured reason before policy use.

### Scenario: OpenUSD cost and determinism gate

- Given: the fixed fixtures above and one representative integrated residential
  scene under `ci_fast`, `review`, and `perception_eval` profiles.
- When: two clean compilations and two warm compilations record neutral compile,
  USD export/open, Genesis build/reset/step/render, peak memory, artifact bytes,
  and prim/entity/mesh/material/triangle counts.
- Then: both runs produce identical neutral, canonical stage-inventory, and
  sidecar digests; results remain within checked-in profile budgets; USDC binary
  bytes are not treated as semantic identity; and unsupported or materially
  slower/larger stage behavior blocks the owning foundation batch. A shared
  USD/sidecar-driven native-primitive loader is allowed when it preserves
  primitive collision or performance; an independent semantic-object path that
  bypasses the compiled artifacts is not.

### Scenario: Qualified deterministic robot spawn

- Given: an accepted scene manifest, its bound robot-description revision, and
  its declared reset configuration.
- When: M8 qualifies every spawn candidate and the scene is reset repeatedly in
  Genesis using its deterministic default spawn.
- Then: the same stable spawn ID, `T_site_chassis` XYZ metres and normalized
  XYZW quaternion, zero linear/angular base velocity, stable-ID-keyed
  mast/joint/stabilizer state, and operating mode are produced; the complete
  reset-state robot has no unintended penetration/contact, has valid intended
  support contacts, is stable, is inside the task region and autonomous site
  boundary, and is connected to the
  profile-required route or safe retreat. Mutating the robot revision,
  transform, support, clearance, boundary, or required connectivity fails with
  a structured reason rather than relocating the robot.

### Scenario: Varied terrain and constrained access

- Given: a fixed profile requiring a side entrance, mixed surfaces, elevation
  change, irregular ground, steps or stairs, trees, stone/concrete/dirt surface
  transitions, neighbourhood context, walls, clutter, and a nearby car.
- When: the generator validates the property and navigation task.
- Then: the scene contains a coherent traversable route to at least one
  approach pose, labels blocked or unsafe alternatives, preserves the site
  boundary buffer, and exposes the terrain and obstacle ground truth needed to
  explain each result.

### Scenario: Uneven grass changes the stability decision

- Given: a fixed-seed grass region with correlated micro-relief, a root-driven
  rise or depression, surface confidence/risk semantics, and candidate wheel and
  stabilizer support locations.
- When: terrain validation, route evaluation, cleaning-base selection, and
  Genesis materialization run.
- Then: neutral height/normal/support queries agree with materialized terrain
  within tolerance; driving and mast/stabilizer authorization use their distinct
  limits; the result differs from an unsafe flat-plane assumption where
  required; and no claim of deformable turf or bearing capacity is made.

### Scenario: Height-field boundary and unsupported terrain

- Given: split levels with steps, a kerb or retaining face, a deep drain or
  other feature that cannot be faithfully represented as a single-valued height
  field, plus adjacent continuous lawn or driveway relief.
- When: the generator validates and materializes the scene.
- Then: continuous ground uses the one scene-wide collision-bearing height map,
  structural or multi-valued features use joined explicit geometry, sub-grid
  hazards are conservatively inflated or rejected, and unsupported topology
  fails with a stable reason rather than becoming a false ramp or flat patch.

### Scenario: Genesis soft-ground decision gate

- Given: an equivalent fixed terrain profile under the required rigid Genesis
  `Terrain` baseline and a candidate supported Genesis MPM/FEM/PBD soft-body
  composition.
- When: compatibility, coupling, robot support/stability behavior, determinism,
  timestep/substeps, solver domain/resolution, build/step cost, and memory are
  measured.
- Then: M8 adopts the soft profile only if it changes a required stability or
  authorization result with acceptable reproducibility and cost; otherwise it
  retains rigid terrain plus conservative soft-ground semantics, records the
  limitation, and implements no custom ground physics.

### Scenario: Invalid generated composition

- Given: a placement that intersects a building, floats above terrain, puts a
  pane outside its facade, disconnects a required route, violates lot bounds,
  or references a missing semantic object.
- When: scene validation runs before Genesis materialization.
- Then: generation fails with a stable structured reason code and no partial
  scene is presented to policy as valid.

### Scenario: Required catalog coverage

- Given: the checked-in acceptance seeds and their declared coverage tags.
- When: the coverage evaluation runs.
- Then: every minimum catalog family is present in at least one valid rendered
  scene, the report identifies the seeds that cover it, and missing coverage
  fails the evaluation.

### Scenario: Imported clutter uses the shared asset path

- Given: representative car, shovel, tyre, bench, bin, tool, toy, and garden-
  furniture source assets with provenance and interaction-role assignments.
- When: the versioned asset preparation and scene compilation pipeline runs.
- Then: every asset has a normalized decimated runtime mesh, centrally derived
  bounds, source/derived hashes, and visual evidence; reachable or protected
  assets render and collide through that accepted runtime mesh unless measured
  evidence selects a verified coarse proxy; provably unreachable context omits
  physics geometry; and adding assets requires no per-kind bounds or asset-
  specific Genesis materialization code.

### Scenario: Performance-bounded realistic rendering profiles

- Given: representative fixed seeds containing an active property, mixed
  ground, windows/glass, vegetation, vehicles, clutter, adjacent lots, and
  neighbourhood context.
- When: the same neutral scenes render under the versioned `ci_fast`, `review`,
  and `perception_eval` profiles.
- Then: each profile uses its declared mesh LODs, texture channels, lighting,
  cameras, resolution, and deterministic visual choices; measured build,
  render, step, memory, triangle, texture, and entity costs satisfy its recorded
  budgets; and profile/LOD changes preserve semantic IDs, collision outcomes,
  cleanability geometry, and required camera ownership labels.

### Scenario: Real-world per-image implementation closure

- Given: the unchecked implementation and policy/evaluation items under every
  Dublin and Tralee reference image.
- When: M8 completion is evaluated.
- Then: each item links to a supported generator/materializer capability,
  deterministic test, and review artifact, or remains unchecked with an
  explicit scope decision; visual similarity alone cannot close an item.

### Scenario: Owner-declared backyard checklist closure

- Given: the unchecked backyard implementation and policy/evaluation items for
  which no source images are currently available.
- When: M8 completion is evaluated.
- Then: each item links to a supported generator/materializer capability,
  deterministic test, and review artifact, or remains unchecked with an
  explicit scope decision; generated visual plausibility alone cannot close it.

### Scenario: Visual-only neighbourhood materialization

- Given: generated neighbourhood buildings, roofs, vegetation, vehicles, and
  street context entirely outside the compiled 3D task interaction region.
- When: the Genesis adapter materializes the scene.
- Then: before scene build, those objects use `gs.materials.Kinematic()` and
  become actual kinematic-solver-owned `KinematicEntity` objects—not fixed or
  collision-disabled `RigidEntity` objects. They remain visible with stable
  semantic identities, contribute no rigid collision/contact/constraint state,
  and produce the documented default or enabled raycaster behavior. Seeded
  minor visual animation remains kinematic, deterministic in simulation time,
  and outside the region for its full trajectory.

### Scenario: Context object touches or enters the task region

- Given: an object or its visual-animation swept volume initially classified as
  external context touches or enters the task interaction region, or the task
  region expands to include it.
- When: scene validation runs before Genesis materialization.
- Then: the scene rejects the role or promotes the object to
  `STATIC_COLLIDABLE`/`DYNAMIC_RIGID` with a stable reason before relevant
  motion; policy never executes against missing task-relevant collision
  geometry.

### Scenario: Tiered materialization performance evidence

- Given: equivalent fixed-seed generated scenes using all-rigid and tiered
  interaction roles.
- When: the benchmark runs under recorded Genesis/backend configuration.
- Then: it reports build/compile, reset/first-render, step, render, memory, and
  entity/geometry counts and demonstrates a material cost reduction without
  changing task-relevant collisions, safety decisions, or policy outcomes.

### Scenario: Compositional window configuration coverage

- Given: generated/property-based cases spanning opening shape, aspect ratio,
  pane subdivision, operating style, reveal/projection, glazing treatment,
  state, elevation, obstruction, and cleanability.
- When: the window grammar generates, validates, renders, and supplies targets
  to cleaning policy.
- Then: supported combinations retain stable pane identities and exact geometry,
  non-rectangular/multi-plane paths remain bounded to their pane surfaces, and
  unsupported or unsafe combinations produce structured skip/rejection outcomes
  rather than silent rectangular simplification.

### Scenario: Decorative window-strip cleaning topology

- Given: otherwise similar windows configured as true divided lights, exterior
  surface-applied strips, and between-glass or printed decorative grids.
- When: the generator materializes geometry and cleaning policy plans coverage.
- Then: projecting exterior members contribute collision geometry and split the
  cleanable surface using the configured head-clearance margin, internal/visual
  grids do not falsely obstruct the exterior surface, paths never cross an
  exterior strip, and regions too narrow for the head produce a structured
  skip/manual-review outcome.

### Scenario: Customer property inside a generated neighbourhood

- Given: a seed requiring adjacent properties, a street, footpaths, parked
  vehicles, trees, and street infrastructure around the active property.
- When: the scene and semantic operating region are generated.
- Then: the neighbourhood is spatially coherent and visible in the overview
  evidence, while public space, neighbouring lots, and non-target buildings
  remain outside the autonomous work region and cannot contribute target panes.

### Scenario: Compositional garden diversity

- Given: generated/property-based cases varying region counts, front/side/rear
  distribution, adjacency graphs, polygon shapes, elevation bands, materials,
  access connections, structures, vegetation, and clutter density.
- When: the layout grammar generates and validates the cases.
- Then: valid combinations materialize without new whole-garden templates,
  invalid combinations fail with stable reasons, and the diversity report
  demonstrates coverage across every declared variation dimension rather than
  only a fixed list of showcase scenes.

### Scenario: Business-meaningful nominal job

- Given: a fixed nominal property profile and seed.
- When: generation, composition validation, route/base-pose qualification, and
  task-oracle validation run.
- Then: the scene contains at least two target windows and four cleanable panes,
  at least two justified cleaning-base/approach poses, a collision-free route
  from the selected qualified spawn through the required work and into the safe
  completion pose, and unambiguous eligible/required/manual/skip denominators.
  A multi-storey profile covers more than one target height band.

### Scenario: Business exception remains useful and recoverable

- Given: a fixed target blocked by terrain, access, a protected object, mast
  clearance, window geometry, water mode, or an occupied-site change.
- When: qualification runs.
- Then: the target has a stable evidence-backed skip/manual/intervention reason,
  the scene preserves a safe retreat or declares its no-turnaround recovery
  behavior, and the target is not counted as an unexplained policy failure.

### Scenario: Declared coverage must exist

- Given: a profile requests a required feature and a mutation removes its
  geometry, relationship, material, task state, or reviewed asset evidence.
- When: derived coverage evaluation runs.
- Then: the corresponding coverage predicate fails with the affected semantic
  IDs; the requested profile name and tag cannot keep the scene or suite green.

### Scenario: Deterministic occupied-site change

- Given: a fixed scene with a simulation-time gate/door change, vehicle or bin
  obstruction, or vegetation/clutter clearance change.
- When: the event occurs after a route, base pose, or target observation was
  produced.
- Then: affected evidence is invalidated and the expected replan, skip, stop,
  or intervention outcome is deterministic without changing the semantic site
  boundary.

### Scenario: One thousand materially diverse environments

- Given: a preregistered ordered set of exactly 1,000 seeds plus pinned
  generator, capability, asset, material, renderer, Genesis, and task revisions.
- When: the M8 synthesis command runs without seed replacement, retry, or
  post-result filtering.
- Then: all 1,000 environments compile and validate, materialize, reset at their
  qualified deterministic default spawn, and step in Genesis, producing an
  actual low-resolution 3D overview render. Every
  environment has a unique structural-diversity signature derived from
  task-relevant building/lot, window, garden, terrain, access, object,
  neighbourhood, and task composition; colour, lighting, identifiers, seed
  values, or insignificant coordinate jitter cannot create uniqueness. The
  report proves declared per-stratum minima and compatible pairwise coverage,
  records failures and performance without hiding them, and selects the visual
  review sample deterministically from declared strata and extrema.

### Scenario: Business-job handoff and qualification-reservation suites

- Given: at least 12 canonical immutable scenes, at least 100 unique validation
  and 100 separate future-qualification completion-eligible job manifests, and
  a challenge suite spanning the mandatory paper/PRD strata.
- When: the M8 qualification command runs.
- Then: every task oracle is coherent and all required environment metric inputs
  are present; split reservations do not overlap; the manifests are suitable for
  unchanged consumption by M21 reliability and M22 sealed qualification.

### Scenario: Every 3D model receives visual inspection

- Given: a distinct generated geometry/assembly family, imported render LOD or
  collision proxy, terrain/structure join, or fixed reference/business scene.
- When: its implementation or relevant digest changes.
- Then: the model-review renderer emits the canonical views and overlays defined
  by the M8 tracker; the executing agent opens and inspects every image at
  original detail; a digest-bound review record resolves all task-relevant
  defects; and missing, stale, or failed review prevents qualification. The
  final reference/business portfolio receives a second pass from a fresh agent
  context or human.

## Required Verification

```bash
just check
just synthesize-m8-environments count=1000 output_dir=artifacts/milestone-8/synthesis
just evaluate-procedural-environments
```

Both M8 commands are required deliverables. The synthesis command owns the
complete `ENV-012` 1,000-environment corpus. `evaluate-procedural-environments`
must run the neutral property suite, reference-closure suite, Genesis
qualification suite, and business-job handoff suite defined by the M8 delivery
plan; consume the passing synthesis-corpus digest; write the machine-readable
artifacts below; and exit non-zero for failed, missing, or falsely declared
required coverage. Unsupported and explicitly approved-deferred requirements
remain visible and do not count as passed.

## Demonstration Or Evaluation Artifacts

- The preregistered 1,000-seed synthesis-corpus manifest, 1,000 unique
  structural-diversity signatures, per-scene Genesis build/reset/step results,
  low-resolution actual-3D overview render index, stratum/pairwise coverage
  report, performance summary, and deterministic visual-review sample.
- Machine-readable scene manifests for fixed regression and evaluation seeds.
- A coverage matrix mapping every required catalog family to scene seeds and
  semantic identifiers.
- A diversity report covering garden region counts, adjacency/connectivity,
  shape classes, elevation bands, materials, access relationships, structures,
  vegetation, and clutter compositions across fixed and generated cases.
- A validation report listing generation profile, geometry checks, task
  reachability, and any intentional exceptions.
- Rendered overview and task-relevant camera views assembled into a contact
  sheet for human review.
- Fast-CI, realistic review, and perception-evaluation render manifests,
  performance reports, contact sheets, and diagnostic views for material class,
  normals, depth, semantics, interaction roles, LODs, and asset provenance.
- Terrain manifests, resolution/performance reports, neutral-versus-Genesis
  height/contact comparisons, and overlays for height, normals, slope,
  roughness, surface class, support points, and stability margin.
- Neighbourhood overview views that show adjacent lots/buildings, road and
  footpath context, trees, and the active semantic work-region boundary.
- A CLI demonstration that accepts a seed and output directory and exits
  non-zero when generation or validation fails.

## Documentation Impact

- The software implementation plan owns milestone ordering and delivery gates.
- The simulation architecture owns generation, materialization, validation,
  determinism, and scenario-evidence contracts.
- The PRD owns the P0 requirement that representative policy validation use
  varied residential environments rather than only clean, flat test scenes.
- A decision record is required only if implementation selects a consequential
  canonical scene format, terrain representation, or asset-packaging contract
  not already owned by these documents.

## Open Decisions And Escalation Points

- The neutral scene and OpenUSD delivery boundary are selected by
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-compose-from-aggregates-region-trees-and-asset-leaves);
  the native terrain path remains selected by the terrain requirements. Fixed
  representative scenes must still pass the recorded parity, determinism,
  identity, physics-role, render, build/reset/step, memory, and artifact-size
  gates before semantic-object paths that bypass the compiled USD/sidecar are
  removed. Geometry-form native-primitive import may remain when parity evidence
  justifies it.
- Establish numeric difficulty ranges from representative Irish/UK property
  evidence where possible. Do not silently turn provisional access widths,
  slopes, or clearances into physical product limits.
- Asset sourcing and distribution are resolved by
  [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2).
  M8 uses a small curated CC0 pack rather than relying on primitives alone or
  importing a large mixed-license library. Revisit only at the decision's
  measured triggers.
- Reconsider or revert OpenUSD only at
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-compose-from-aggregates-region-trees-and-asset-leaves)'s
  measured triggers; do not keep an undocumented semantic-object materializer
  that bypasses the compiled stage and sidecar.
- Stop for direction before introducing a new model provider, proprietary
  dataset, paid asset pack, or licensing obligation.

## Completion Checklist

- [ ] Observable outcome is implemented.
- [ ] Exactly 1,000 preregistered synthesis seeds yield 1,000 valid, materially
      distinct, Genesis-materialized and low-resolution rendered environments
      without retry, replacement, filtering, or superficial-only uniqueness.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [ ] Per-image Dublin and Tralee implementation checklists are resolved with
      capability, test, and artifact evidence or explicit approved deferral.
- [ ] Owner-declared backyard requirements are resolved with capability, test,
      and artifact evidence or explicit approved deferral.
- [ ] Visual-only neighbourhood context preserves renders/semantics, excludes
      physics work, passes conservative promotion tests, and has benchmark
      evidence against the all-rigid baseline.
- [ ] Procedural window configuration requirements are resolved with grammar,
      geometry-validation, deterministic coverage, rendering, and cleaning
      policy evidence or explicit approved deferral.
- [ ] Realistic rendering requirements are resolved with licensed/provenanced
      assets, low-resolution mesh/LOD and surface/texture coverage,
      deterministic renderer profiles, performance evidence, diagnostic
      overlays, and review artifacts or explicit approved deferral.
- [ ] Terrain and ground-stability requirements are resolved with deterministic
      one-map/one-native-entity evidence, explicit non-heightfield structures,
      centre-biased bounded frontage interpolation, surface-specific relief,
      grass/soft-ground semantics, resolution validation, fixed stability
      profiles, Genesis comparisons, diagnostic overlays, and performance
      evidence or explicit approved deferral.
- [ ] Structured faults and rejection reasons are used where applicable.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated refactoring or deferred P2 work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
