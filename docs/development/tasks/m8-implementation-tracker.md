# M8 Procedural Residential Environment Implementation Tracker

Status: In progress
Owner: Maksym Riabov
Scope owner: [M8 procedural residential environment task](./p0-procedural-environments.md)

## Purpose

This is the operational tracker for M8 implementation batches, evidence, and
remaining acceptance work. It does not redefine product requirements,
architecture, or decisions. Those remain authoritative in the linked task,
simulation architecture, Decision 0004, and the M8 research requirements.

The [M8 implementation audit](../milestone-8-procedural-environment-audit.md)
records the current code evidence, measured output shape, and executable gap-
closure criteria behind this checklist. Update the audit measurements when a
merged batch materially changes generator output or qualification evidence.

Mark an item complete only when its implementation, deterministic tests, and
required artifact/evidence exist. A merged foundation is not acceptance
completion unless this tracker says so explicitly.

## Merged Foundations

- [x] Simulator-neutral scene specification, semantic identifiers, fixed-seed
  generation, pre-materialization validation, Genesis reset/step smoke path,
  and review artifact path. Foundation only; it is not yet the required
  aggregate/region-tree model.
- [x] Collision-bearing terrain materialization and initial mixed-ground
  scenarios. Transitional only; this does not satisfy the Genesis terrain
  family, terrain-query, support-evidence, or soft-ground evaluation gates.
- [x] Correct pitched-roof placement, watertight gable-end representation, and
  roof regression checks. The eventual shared geometry contract must express
  this as generic oriented/extruded geometry rather than preserve a gable-only
  special case.
- [x] `ResidentialGenerationProfile`, deterministic profile/seed sampling,
  Dublin/Tralee regression anchors, and a 1,000-sample validation sweep.
  This establishes scalable selection, not complete site composition or visual
  fidelity.
- [x] Rasterizer panorama compositing for fast human review. It is visual-only
  and is not the M8 `review` or `perception_eval` rendering pipeline.

## Active Implementation Checklist

### 1. Shared Scene Compilation

References: [Decision 0004](../../decisions/0004-aggregate-scene-composition.md)
and [M8 task contracts](./p0-procedural-environments.md#contracts-and-invariants).

- [ ] Introduce the shared discriminated geometry contract and centrally derived
  bounds/occupancy/spatial indexes.
- [ ] Compile house, window, and garden/site aggregates through bounded
  ownership/attachment structures into one immutable scene specification.
- [ ] Define and validate foundation/support, door-threshold, step/path,
  extension, gate, and terrain attachment anchors.
- [ ] Replace semantic-kind-specific geometry/bounds dispatch with geometry-form
  dispatch and aggregate compilation.

### 2. Site, Garden, And Access Grammar

- [ ] Implement rooted front/side/rear region trees with bounded subdivision,
  material, elevation, contents, and traversability variation.
- [ ] Derive adjacency, shared boundaries, visibility, and ordinary
  connectivity from compiled geometry; retain named anchors only for deliberate
  connections or blockages.
- [ ] Generate coherent lot footprint, setback, house placement, boundary,
  drive, path, gate, street, and neighbour relationships instead of overlaying
  features on one common site layout.
- [ ] Validate supporting surfaces, no unintended intersections/floating
  geometry, route continuity, clearance, and explicit blocked/unreachable
  outcomes.

### 3. Window Assembly Grammar

Reference: [window configuration requirements](../../research/procedural-environments/window-configuration-requirements.md).

- [ ] Implement facade opening, frame/member, pane/cell, reveal/sill, and
  obstruction ownership with stable local-to-site transforms and normals.
- [ ] Implement bounded rectangular and supported non-rectangular opening and
  pane topology; record unsupported geometry rather than silently approximating
  it.
- [ ] Implement multi-plane bays, porches, conservatories, door glazing, and
  decorative-strip physical classes.
- [ ] Model operable state/swept volume and pane cleanability/skip/manual-review
  outcomes.
- [ ] Connect pane-local cleanable regions and obstruction clearance to approach
  and cleaning-coverage validation.

### 4. Terrain And Stability Evidence

Reference: [terrain and ground-stability requirements](../../research/procedural-environments/terrain-and-stability-requirements.md).

- [ ] Replace the transitional hand-authored terrain path with the validated
  Genesis terrain-family composition required for residential grass, drives,
  gravel/dirt, slope, roughness, and hard-surface variation.
- [ ] Expose simulator-neutral height, normal, grade/cross-slope, roughness,
  surface-confidence, and support-suitability queries.
- [ ] Join height-field ground to explicit steps, kerbs, retaining faces, drains,
  and other multi-valued structural geometry without false ramps or cracks.
- [ ] Exercise terrain-aware route, cleaning-base, stabilizer, and mast safety
  decisions with fixed success and failure profiles.
- [ ] Run the bounded Genesis beyond-rigid ground compatibility/cost evaluation;
  retain rigid terrain plus conservative semantics unless measured results meet
  the documented gate.

### 5. Imported Assets And Realistic Rendering

Reference: [realistic rendering pipeline requirements](../../research/procedural-environments/realistic-rendering-pipeline-requirements.md).

- [ ] Define versioned visual-asset, surface/texture, render-mesh LOD, renderer,
  lighting, camera, and provenance catalogs.
- [ ] Implement the shared asset preparation path: normalized units/origins,
  decimated render meshes, hashes/licenses, derived bounds, anchors, and
  generic conservative collision proxies.
- [ ] Replace primitive visual stand-ins for cars, vegetation, bins, bicycles,
  furniture, tools, toys, and street furniture with catalog-backed leaves.
- [ ] Implement deterministic `ci_fast`, `review`, and `perception_eval`
  profiles without changing semantic, collision, or cleanability truth.
- [ ] Add supported RGB/depth/normal/semantic/collision/cleanability diagnostics,
  visual contact sheets, and measured render/build/step/memory budgets.
- [ ] Move any retained panorama/HDRI asset into the versioned catalog with
  provenance and renderer-profile compatibility; do not count it as realistic
  lighting by itself.

### 6. Coverage, Evidence, And Acceptance

- [ ] Map every Dublin and Tralee per-image checklist item to a generator or
  materializer capability, deterministic test, and review artifact; retain an
  explicit gap where evidence is unavailable.
- [ ] Close the owner-declared backyard checklist with fixed profiles and
  generated coverage, while recording the absence of photographic evidence.
- [ ] Publish the capability manifest: supported/unsupported geometry, region,
  terrain, material, renderer, and asset combinations plus complexity bounds.
- [ ] Produce fixed-seed and broader profile/seed diversity reports, manifests,
  coverage matrices, and reproducible review contact sheets.
- [ ] Replace requested-tag reporting with typed predicates over compiled
  geometry, relationships, materials, task state, and reviewed assets; record
  matching semantic IDs and fail false declarations.
- [ ] Add the immutable task oracle required by product requirements `ENV-001`
  through `ENV-004`, including justified reachability, routes, base poses,
  water/hose constraints, expected outcomes, safe completion/retreat, and
  unambiguous business-metric denominators.
- [ ] Publish at least 12 immutable business-job handoff scenes spanning the
  required property, access, terrain, occlusion, clutter, water, and deterministic
  occupied-site-change cases for unchanged M10 consumption.
- [ ] Add `just evaluate-procedural-environments`; make it run and report the
  neutral property, reference closure, Genesis qualification, and business-job
  suites and fail on missing or falsely declared required evidence.
- [ ] Benchmark all-rigid versus tiered visual-only materialization and preserve
  task-relevant collision, safety, policy, and raycasting behavior.
- [ ] Run the complete M8 acceptance suite only after every prerequisite above
  is complete; do not infer milestone completion from a hero render or a valid
  primitive scene.

## Business-Outcome Acceptance Checklist

These criteria express what M8 must make possible for a product reviewer,
operator, or policy evaluator. They deliberately do not prescribe the internal
data structures, Genesis APIs, asset formats, or geometry algorithms used to
achieve them. Mark a criterion complete only with the stated review evidence.

### 1. Representative Sites Are Recognizable And Varied

- [ ] A reviewer can inspect deterministic contact sheets and recognize a
  credible range of occupied Irish residential work sites: dense terraces,
  raised/basement frontages, semis, detached homes, bungalows, extensions,
  gardens, streets, and neighbouring context.
- [ ] The review portfolio does not present the same property repeatedly with
  superficial object changes. It visibly varies building form, setback,
  window/door arrangement, access, boundary, garden use, terrain, occupancy,
  and surrounding street context.
- Evidence: fixed reference anchors, a broader seeded review set, visual
  contact sheets, and an explicit review record of remaining visual gaps.

### 2. The Environment Explains Whether A Job Is Feasible

- [ ] For every generated site, a reviewer can identify the customer property,
  public space, neighbours, target windows, plausible approach/base areas, and
  protected or excluded objects from the manifest and overlays.
- [ ] The environment can truthfully distinguish a reachable cleanable pane
  from a blocked, unsafe, occluded, unsupported, or manual-review case rather
  than manufacturing a route or a cleaning pose.
- [ ] Every nominal business-job scene contains at least two target windows and
  four cleanable panes, at least two justified approach/base poses, and a valid
  in-region path from start through required work to safe completion. Exception
  scenes preserve safe retreat or declare an explicit recovery outcome.
- Evidence: deterministic scene manifests, semantic/collision/cleanability
  overlays, approach/skip outcomes, and fixed success plus failure scenarios.

### 3. Window Tasks Reflect What Is Actually In Front Of The Robot

- [ ] A reviewable window assembly distinguishes separate panes and their
  surrounding frames, projections, openings, and obstructions, so the system
  does not treat an entire facade or conservatory as one generic rectangle.
- [ ] A customer-facing cleaning outcome can say which glass is automatically
  cleanable, skipped, or needs manual review, with a stable reason when shape,
  access, opening state, decorative members, or clearance make routine cleaning
  inappropriate.
- Evidence: representative multi-pane, bay, porch/conservatory, door-glazing,
  open/obstructed, and unsupported-geometry scenarios with per-pane results.

### 4. Ground And Access Change the Operational Decision

- [ ] A reviewer can see and reproduce cases where a route is slow or blocked,
  where a base pose is usable or rejected, and where a site is driveable but not
  suitable for stabilized mast cleaning.
- [ ] Stairs, retaining edges, narrow passages, soft/uncertain ground, slopes,
  vehicles, vegetation, gates, and utilities affect the outcome in a way that
  is visible in the scene and recorded in the reason/evidence artifact.
- Evidence: fixed terrain/access profiles, height/support/stability overlays,
  policy results, and Genesis comparison artifacts.

### 5. Visual Context Is Useful Without Weakening Safety

- [ ] Streets, neighbours, vehicles, vegetation, and street furniture make the
  scene understandable to a human reviewer and later perception experiments,
  while the autonomous work region remains limited to the customer property.
- [ ] A visually convincing object never creates false collision, support, or
  raycasting evidence; task-relevant obstacles remain represented by the
  appropriate safety-relevant geometry.
- Evidence: customer/public/neighbour overlays, interaction-role diagnostics,
  visual-only versus collidable comparison scenarios, and boundary tests.

### 6. The Portfolio Is Reproducible And Scales Beyond Showcase Scenes

- [ ] The same supplied profile and seed recreate the same site, visual choices,
  job-relevant geometry, and classification result.
- [ ] A supplied family profile can generate a large, diverse portfolio for
  regression and evaluation without hand-authoring a new house for each scene.
- [ ] Coverage is derived from scene evidence rather than requested profile
  names or tags, and compatible declared window and garden/site axes meet the
  checked-in pairwise-coverage gate.
- Evidence: profile definitions, generation-decision manifests, deterministic
  replay checks, diversity/coverage reports, and a documented batch evaluation.

### 7. Visual Review Is Honest About Scope

- [ ] The `ci_fast`, review, and perception-evaluation artifacts make their
  renderer, lighting, asset, and surface limits clear. A fast fallback backdrop
  or debug proxy cannot be presented as realistic lighting or real-world visual
  validation.
- [ ] Every visible mesh, texture, and lighting asset used for realistic review
  is traceable to an allowed source and has stable provenance.
- Evidence: renderer-profile manifests, asset provenance catalog, diagnostic
  overlays, and recorded build/render/memory budgets.

## Current Completion Rule

M8 is **not complete**. The checked foundations above are intentionally
insufficient for the aggregate, window, terrain/stability, asset/rendering, and
evidence requirements. Completion requires every unchecked item to close with
the linked task's required tests and artifacts, followed by the M8 acceptance
gate.
