# M8 Procedural Residential Environment Implementation Tracker

Status: In progress
Owner: Maksym Riabov
Scope owner: [M8 procedural residential environment task](./p0-procedural-environments.md)

## Purpose

This is the operational tracker for M8 implementation batches, evidence, and
remaining acceptance work. It does not redefine product requirements,
architecture, or decisions. Those remain authoritative in the linked task,
simulation architecture, Decision 0004, and the M8 research requirements.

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
- [ ] Benchmark all-rigid versus tiered visual-only materialization and preserve
  task-relevant collision, safety, policy, and raycasting behavior.
- [ ] Run the complete M8 acceptance suite only after every prerequisite above
  is complete; do not infer milestone completion from a hero render or a valid
  primitive scene.

## Current Completion Rule

M8 is **not complete**. The checked foundations above are intentionally
insufficient for the aggregate, window, terrain/stability, asset/rendering, and
evidence requirements. Completion requires every unchecked item to close with
the linked task's required tests and artifacts, followed by the M8 acceptance
gate.
