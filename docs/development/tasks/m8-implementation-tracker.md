# M8 Procedural Residential Environment Execution Tracker

Status: In progress; foundation implemented, milestone not accepted
Owner: Maksym Riabov
Scope owner: [M8 procedural residential environment task](./p0-procedural-environments.md)
Audited code revision: `bb221fe`

## Purpose

This is the single operational execution ledger for M8. It records what exists,
the dependency-ordered implementation batches, the exact evidence needed to
close each batch, and the final milestone gate. The PRD, M8 task, simulation
architecture, and decisions remain authoritative when they conflict with this
tracker.

This document is intentionally detailed enough for the following instruction:

> Complete M8 from the execution tracker. Start with the first unchecked batch
> whose dependencies are complete. Implement its deliverables, run its named
> checks, publish its evidence, update the tracker, open and merge its PR after
> required checks pass, rebase the next worktree on `origin/main`, and continue
> until `M8-FINAL` passes. Stop only at an escalation condition named here or in
> repository instructions.

That instruction does not authorize weakening a requirement, inventing a
physical claim, adding a major framework, accepting unknown asset licensing, or
silently changing a product threshold. It does authorize the ordinary code,
test, artifact, documentation, PR, CI-repair, and merge work explicitly listed
below.

## How To Execute And Update This Tracker

1. Work in one feature worktree and PR per batch ID unless the batch explicitly
   permits a split. Do not combine unrelated batch IDs merely because files
   overlap.
2. Select the first batch whose dependencies are checked. If two batches are
   unblocked, use the lower ID unless a currently failing acceptance gate makes
   the other one a direct prerequisite.
3. Before implementation, copy the batch's deliverables and acceptance checks
   into the PR description. The PR is incomplete if any item is omitted.
4. Mark a batch complete only after its implementation is merged to `main`, all
   named automated checks pass, and every named artifact is committed or linked.
5. A requested profile tag, a green unit test, or an attractive render is never
   evidence by itself. Evidence comes from compiled geometry/task predicates,
   Genesis observations where required, and recorded review/benchmark outputs.
6. If a batch discovers an unsupported case, add it to the versioned capability
   manifest and produce the required structured outcome. Do not silently
   simplify it into a supported case.
7. After each merge, update the baseline measurements and batch status if the
   merged output changed them materially.
8. Any batch that creates or changes visible geometry, an imported asset,
   material/texture, lighting, LOD, or scene composition must complete the
   visual validation protocol below. Automated geometry checks and successful
   image generation do not replace visual inspection.

Status notation:

- `[x]` merged and accepted for that batch's stated scope.
- `[ ]` not accepted, including partial or unmerged implementations.
- `BLOCKED(decision)` only when repository escalation rules require an owner
  choice. The blocker must name the exact alternatives and evidence gathered.

## Complexity And Delivery Map

Complexity records implementation and verification surface, not elapsed time.
`S` is one narrow PR, `M` is one normal PR, `L` is two or three dependent PRs,
and `XL` is a program area decomposed below and must never be attempted as one
PR.

| Area | Complexity | Expected PRs | Depends on | Completion batch |
| --- | --- | ---: | --- | --- |
| Qualification harness, evidence schemas, and visual QA | L | 3 | current foundation | `QH-3` |
| Shared geometry and composition | XL | 6 | `QH-3` | `CMP-3` |
| Site, garden, access, and task grammar | XL | 5 | `CMP-3` | `SITE-5` |
| Window assembly and cleanability | XL | 5 | `CMP-3`, `QH-1` | `WIN-5` |
| Terrain and stability evidence | XL | 5 | `GEO-3`, `SITE-1` | `TER-5` |
| Imported assets | XL | 4 | `GEO-2`, `QH-1` | `AST-3` |
| Realistic rendering | XL | 4 | `AST-2`, `WIN-2`, `TER-2` | `REN-4` |
| Visual-only context and cost proof | L | 2 | `SITE-4`, `AST-2` | `CTX-2` |
| Occupied-site state changes | L | 2 | `SITE-4`, `AST-2` | `DYN-2` |
| Reference and business-suite closure | XL | 4 | all area completion batches | `QUAL-4` |
| Final milestone decision | M | 1 | `QUAL-4` | `M8-FINAL` |

Expected total: 41 coherent PRs. A batch may be split only when its PR exceeds
repository file-size/reviewability limits; the split retains one acceptance gate
and remains unchecked until all parts merge.

## Mandatory Visual Validation Protocol

### What Counts As A Model

A review unit is every distinct imported mesh/LOD, generated geometry form,
procedural assembly family, structural composition variant, window family,
terrain/structural join family, vegetation form, and fixed reference/business
scene. Parameter changes that alter topology, proportions, silhouette, member
placement, surface mapping, or collision proxy create a new review unit. Colour-
only seeded variants do not each require a separate unit unless they expose a
material/lighting failure.

### Required Views

Every isolated model review contains:

- front, rear, left, right, top, and bottom orthographic views;
- two perspective three-quarter views from opposite corners;
- a scale grid and a dimensioned human/robot or metre reference;
- neutral studio lighting plus one representative in-scene lighting view;
- solid-surface and wireframe/edge views;
- surface-normal, semantic/member-ID, world-bounds, and collision-proxy overlays;
  and
- attachment anchors, support/contact areas, cleanable regions, or interaction
  envelopes when the model owns those semantics.

Whole-scene review additionally contains overview, street, facade-normal,
oblique, robot-height, cleaning-head, side-access, and backyard views. Terrain
reviews include height, normal, slope, material, support, and structural-join
overlays. Window reviews include pane boundaries/IDs, normals, approach vectors,
physical decorative members, clearance expansion, cleanable islands, and
excluded regions.

### Agent Inspection Requirement

The executing coding agent must open every required image at original detail
with the available image-viewing tool and inspect it. It must not infer visual
quality from file existence, render success, image dimensions, hashes, or
automated pixel statistics. The agent records one review result per review unit:

- model ID, model digest, generator/asset/renderer revisions, seed if generated,
  camera/view manifest, and reviewer agent/run identifier;
- `PASS`, `FAIL`, or `DEFERRED` for geometry coherence, proportions/scale,
  attachment/support, intersections/floating, normals/topology, material/UV,
  transparency/glass, collision-proxy fit, LOD transition, repetition, lighting,
  and task readability;
- each defect's view, description, severity, affected semantic IDs, and fix or
  approved deferral; and
- the final inspected artifact digests so a later model change invalidates the
  prior review automatically.

An agent may approve its own implementation review, but the final fixed
reference/business portfolio must also have a second visual-review pass by a
fresh agent context or a human. Conflicting verdicts remain failed until resolved
in the review record.

### Visual Pass Rules

- Any unresolved defect that changes physical/task interpretation, scale,
  support, collision, cleanability, site ownership, access, or reference-family
  recognition fails the batch.
- Cosmetic defects may be deferred only with severity, rationale, owner, and a
  linked approved PR/decision. Deferred defects remain visible in M8-FINAL.
- A model digest change invalidates its prior review. The required views must be
  regenerated and reinspected.
- Procedural families require visual inspection of every fixed reference anchor,
  every business-handoff scene, and a deterministic stratified sample covering
  each topology/material/complexity bucket. The qualification manifest records
  the sampling rule and proves every bucket has at least two reviewed seeds.
- Imported assets require inspection of every accepted render LOD and collision
  proxy. A lower LOD is not assumed correct because the highest LOD passes.
- Passing visual review never overrides failed geometry, safety, licensing,
  performance, or deterministic tests.

## Current Merged Foundation And Measured Limits

### Accepted Foundation

Current implementation map:

- [`domain/procedural_environment.py`](../../../src/robot_cleaner/domain/procedural_environment.py):
  neutral models, semantic enums, primitive geometry, typed residential
  generation profiles, and validation outcomes;
- [`policy/procedural_environment.py`](../../../src/robot_cleaner/policy/procedural_environment.py):
  fixed profiles, scene assembly, transitional validation, and transitional
  hand-authored height fields;
- [`policy/residential_architecture.py`](../../../src/robot_cleaner/policy/residential_architecture.py):
  frontage sampling plus current house/neighbour shell construction;
- [`simulation/genesis/procedural.py`](../../../src/robot_cleaner/simulation/genesis/procedural.py):
  Genesis materialization and perspective review rendering;
- [`simulation/procedural_review.py`](../../../src/robot_cleaner/simulation/procedural_review.py):
  top-down debug rendering and requested-tag CSV; and
- [`tests/general/test_procedural_environment.py`](../../../tests/general/test_procedural_environment.py)
  plus [`tests/genesis/test_procedural_environment.py`](../../../tests/genesis/test_procedural_environment.py):
  current neutral and Genesis evidence.

- [x] Frozen simulator-neutral Pydantic scene specification with seed,
  generator revision, asset-catalog revision, semantic IDs, primitive objects,
  height field, site regions, approach pose, decisions, and coverage tags.
- [x] Deterministic `ResidentialGenerationProfile`, frontage sampling, 44 fixed
  profiles including Dublin/Tralee reference anchors, and a 1,000-sample valid-
  scene sweep.
- [x] Metric house shells with real front-facade apertures, frames, sills,
  rectangular panes, doors, pitched roof members, watertight gables, chimney,
  gutter/downpipe, steps, and optional porch, bay, or conservatory.
- [x] Genesis isolation, height-field materialization through
  `gs.morphs.Terrain`, stable semantic entity mapping, headless build/step, and a
  perspective review render.
- [x] Basic pre-materialization checks, top-down debug overview, declared-tag
  CSV, manifest/validation CLI outputs, and current general/Genesis/render tests.
- [x] Rasterizer sky panorama compositing for human orientation only. It is not
  realistic lighting or an accepted rendering profile.

### Reproducible Baseline Inventory

The audit ran all 44 fixed profiles at seeds `0`, `1`, `2`, and `3`:

- 176 valid generated scenes with 72 to 107 objects each;
- 36 ordered semantic-ID topologies and 106 geometry signatures;
- exactly one approach pose, two no-go regions, one lot shape, and one stay-
  region shape in every scene;
- 12 terrain manifests and eight or nine visual-only entities per scene;
- generated frontage kinds include lawns, compact gravel, fences, hedges,
  railings, shrubs, planters, bicycles, bins, wires, canopies, and water
  exclusions; and
- generated materials still omit dirt, soil, loose gravel, mud-risk, decking,
  and other required ground cases.

### Known Invalid Completion Shortcuts

- Coverage CSV rows copy requested tags; they do not prove the feature exists.
- Reachability is a manually assigned pane boolean, not a route/base/stability/
  mast/geometry result.
- The lot, task regions, route intent, rear objects, and approach pose remain
  substantially fixed across profiles.
- House and scene construction directly emit a flat object list; Decision 0004
  aggregate compilers and region trees do not exist.
- Windows are a small rectangular set without pane-local polygons, transforms,
  normals, member graphs, states, decorative-strip classes, or cleanable islands.
- Terrain relief is authored by a repository sine function and has no normal,
  slope, surface-ownership, confidence, or support-suitability query contract.
- Cars, vegetation, and clutter are primitive stand-ins, not catalog-backed
  imported assets.
- Rendering is kind-coloured debug geometry without the required surfaces,
  textures, glass, LODs, lighting profiles, diagnostics, or numeric budgets.
- Visual-only validation uses one hard-coded rectangle and has no promotion or
  all-rigid/tiered cost evidence.
- The current validator does not cover most promised composition, support,
  clearance, reference, or task failure paths.

## Workstream 0: Qualification Harness

### QH-1 — Capability, Coverage, And Result Schemas

Complexity: `M`
Depends on: current foundation

Deliver:

- Versioned capability manifest models for geometry forms, aggregate/region
  relations, window axes, terrain/material families, assets, renderer profiles,
  complexity bounds, compatible pairs, and explicit unsupported combinations.
- Typed coverage predicates whose results contain capability ID, pass/fail/
  unsupported/deferred state, matching semantic IDs, seed, and all relevant
  revisions.
- Typed qualification result and artifact-index models. `deferred` requires an
  owner, rationale, and approving decision/PR; it never counts as pass.
- A deterministic digest covering every input that can change scene or expected
  task truth.

Acceptance:

- [x] `tests/general/test_m8_capability_manifest.py` proves schema versioning,
  stable serialization/digests, compatible-pair enumeration, and rejection of
  unknown capability IDs.
- [x] Removing scene evidence makes a previously passing predicate fail even
  when the requested profile tag remains present.
- [x] Unsupported and deferred outcomes are distinct from pass in both JSON and
  summary counts.
- [x] `just check` passes.

Artifacts: checked-in example capability manifest and qualification-result JSON
in [PR #31](https://github.com/MRiabov/robot_cleaner/pull/31).

### QH-2 — One Qualification Command And Four Suite Runners

Complexity: `L` (may split runner implementation from Justfile/CLI integration)
Depends on: `QH-1`

Deliver:

- `just evaluate-procedural-environments` as the only M8 completion command.
- Separate neutral-property, reference-closure, Genesis-qualification, and
  business-job suite runners behind that command.
- Output directory containing revisions, per-scene results, suite summaries,
  deterministic digests, coverage matrices, cost reports, and artifact index.
- Non-zero exit for failed/missing required evidence, digest mismatch, false
  coverage, budget violation, or unexpected unsupported/deferred outcome.

Acceptance:

- [x] Unit tests inject one failure of each result class and assert non-zero
  summary/CLI behavior.
- [x] Two runs over identical fixture inputs produce byte-identical neutral JSON
  and artifact indexes; renderer numeric/image tolerances are recorded separately.
- [x] A suite can be selected for development, but the default command runs all
  four and cannot be made green by omitting a registered scene.
- [x] Before M8 is complete, the default command writes the full report and exits
  with the documented `M8_INCOMPLETE` status because later required items are
  missing. Tests assert that expected non-zero outcome. Only `M8-FINAL` changes
  the complete suite's expected exit to zero.
- [x] `just check` passes.

Artifacts: `docs/evaluations/milestone-8/README.md`; the first generated
qualification summary and its reproducible companion artifacts are written
beneath `artifacts/milestone-8/<qualification-input-digest>/` by
[`just evaluate-procedural-environments`](https://github.com/MRiabov/robot_cleaner/pull/33),
with the tracker-layout correction merged in
[PR #34](https://github.com/MRiabov/robot_cleaner/pull/34). Generated bulk
output follows repository artifact policy.

### QH-3 — Model Review Renderer And Visual-Inspection Records

Complexity: `M`
Depends on: `QH-1`, `QH-2`

Deliver:

- A deterministic model-review renderer producing the isolated and whole-scene
  views and overlays defined by the mandatory visual validation protocol.
- `just render-m8-model-review <model-id>` and a batch form consumed by
  `just evaluate-procedural-environments`.
- Typed visual-review record, defect, disposition, camera-manifest, model-digest,
  and artifact-digest schemas.
- A review-unit registry derived from compiled generator capabilities and asset/
  visual catalogs. Every visible compiled object references a registered review
  unit and digest; an unreviewed or stale digest fails qualification.
- Review invalidation when geometry, asset, material, LOD, renderer, camera, or
  relevant generator digest changes.

Acceptance:

- [x] A current box, sloped roof/gable, generic imported test mesh/proxy, and
  complete-scene fixture each produce all applicable views and overlays with
  stable camera manifests. Later geometry, window, terrain, and asset batches
  add their production review units through this same renderer.
- [x] Tests deliberately introduce wrong scale, floating placement, inverted
  normals, interpenetration, bad proxy fit, stretched UV, transparent-surface
  ordering, and missing-view defects; none can receive a passing complete record.
- [x] Changing each tracked digest invalidates the prior visual review.
- [x] Adding a visible compiled object with no current passing review record makes
  qualification fail and identifies its review-unit ID and digest.
- [x] The executing agent opens and inspects the fixture outputs at original
  detail, commits the review records, and resolves every non-cosmetic defect.
- [x] `tests/general/test_m8_visual_review_records.py`, rendering integration
  tests, `just check`, and the model-review command pass.

Artifacts: canonical fixture contact sheets, camera manifests, model/asset
digests, and signed-off visual-review records in
[`docs/evaluations/milestone-8/current/`](../../../evaluations/milestone-8/current/),
implemented in [PR #37](https://github.com/MRiabov/robot_cleaner/pull/37) and
bound to compiled visible semantics in
[PR #38](https://github.com/MRiabov/robot_cleaner/pull/38).

## Workstream 1: Shared Geometry And Composition

### GEO-1 — Discriminated Geometry And Transform Kernel

Complexity: `M`
Depends on: `QH-3`

Deliver:

- One transform convention and typed local-to-parent/site composition.
- Shared geometry forms: oriented primitive, extruded polygon, height-field
  reference, and imported triangle-mesh reference. Preserve the gable only by
  expressing it through the shared vocabulary.
- Central world-space vertices/planes where defined and axis-aligned world bounds
  derived from geometry plus transform.

Acceptance:

- [x] Independent numeric fixtures verify transform composition and world bounds
  for translated/rotated boxes, sloped roof members, extruded non-rectangular
  polygons, and imported-mesh fixture bounds within `1e-6 m`.
- [x] No semantic kind supplies or dispatches bounds.
- [x] Existing house/roof scenes serialize deterministically after migration and
  Genesis materialization preserves their semantic IDs.
- [x] `tests/general/test_scene_geometry_kernel.py` and `just check` pass.

Artifacts: v4 geometry-kernel digest-bound review records and canonical views in
[`docs/evaluations/milestone-8/current/`](../../../evaluations/milestone-8/current/),
refreshed and inspected in [PR #41](https://github.com/MRiabov/robot_cleaner/pull/41).

### GEO-2 — Central Spatial Queries And Index

Complexity: `L`
Depends on: `GEO-1`

Deliver:

- Broad-phase spatial index derived only from compiled world geometry.
- Typed overlap, containment, clearance/distance, support-contact candidate, and
  ray/visibility query interfaces for supported forms.
- Exact or conservative result classification recorded per query; unsupported
  exact queries fail explicitly.

Acceptance:

- [x] Rotated, vertically separated, touching, contained, and disjoint fixtures
  defeat the current two-dimensional axis-aligned false positives/negatives.
- [x] Indexed broad-phase candidates contain every brute-force intersecting pair
  over at least 1,000 generated geometry sets; no false negatives.
- [x] Semantic kind changes do not change geometric query results.
- [x] `tests/general/test_scene_spatial_queries.py` and `just check` pass.

Artifacts: deterministic query evidence and 1,000-set broad-phase coverage in
[`tests/general/test_scene_spatial_queries.py`](../../../tests/general/test_scene_spatial_queries.py),
merged in [PR #43](https://github.com/MRiabov/robot_cleaner/pull/43).

### GEO-3 — Surface, Elevation, And Support Queries

Complexity: `M`
Depends on: `GEO-2`

Deliver:

- Central queries for owning/supporting surface, height, normal, local grade,
  clearance above surface, and conservative support footprint.
- Query evidence containing geometry IDs, coordinates, tolerances, and reason.

Acceptance:

- [x] Fixtures cover flat, sloped, stepped, height-field, overhanging, unsupported,
  and multiple-candidate surfaces.
- [x] Floating by more than the versioned placement tolerance and unintended
  embedment fail with distinct reason codes.
- [x] Results remain invariant under semantic-kind renaming.
- [x] `tests/general/test_scene_surface_queries.py` and `just check` pass.

Artifacts: deterministic surface/support query evidence in
[`tests/general/test_scene_surface_queries.py`](../../../tests/general/test_scene_surface_queries.py),
merged in [PR #45](https://github.com/MRiabov/robot_cleaner/pull/45).

### CMP-1 — Aggregate Input Contracts And Compiler Protocol

Complexity: `M`
Depends on: `GEO-1`, `QH-1`

Deliver:

- Acyclic single-parent house structural tree, bounded window-member graph, and
  rooted site/garden region-tree input contracts.
- Imported asset leaves as data references, not procedural component classes.
- One compiler protocol producing the immutable flat scene plus provenance from
  each compiled object back to aggregate/member/region input.

Acceptance:

- [x] Valid minimal house, window, garden, and imported-leaf fixtures compile to
  stable ordered IDs and shared geometry.
- [x] Cycles, multiple owners, missing parents, invalid cross-aggregate references,
  and unstable ordering fail with named reasons.
- [x] No aggregate exposes Genesis types or writes custom bounds.
- [x] `tests/general/test_scene_aggregate_compiler.py` and `just check` pass.

Artifacts: deterministic aggregate compiler contracts and named-reason evidence in
[`tests/general/test_scene_aggregate_compiler.py`](../../../tests/general/test_scene_aggregate_compiler.py),
merged in [PR #47](https://github.com/MRiabov/robot_cleaner/pull/47).

### CMP-2 — Named Anchors And Coherent Interfaces

Complexity: `L`
Depends on: `CMP-1`, `GEO-3`

Deliver:

- Typed foundation footprint/datum/support, facade opening, door threshold,
  extension attachment, gate, step, path, and terrain anchor contracts.
- Compile-time tolerance checks and world-space connection evidence.

Acceptance:

- [x] Fixed fixtures prove coherent foundation/terrain embedding, door-to-step,
  step-to-path, gate-to-path, and extension-to-house connections.
- [x] Gaps, overlaps, reversed normals, mismatched elevations, missing anchors,
  and wrong-owner connections fail with stable reasons and involved IDs.
- [x] No public CSG or equivalent BRep is required for these checks.
- [x] `tests/general/test_scene_anchors.py` and `just check` pass.

Artifacts: deterministic world-space anchor connection evidence and named-reason
mutation coverage in [`tests/general/test_scene_anchors.py`](../../../tests/general/test_scene_anchors.py),
merged in [PR #49](https://github.com/MRiabov/robot_cleaner/pull/49).

### CMP-3 — Full Composition Validator And Migration

Complexity: `L`
Depends on: `GEO-2`, `GEO-3`, `CMP-2`

Deliver:

- Migrate current house/site generation through aggregate compilers.
- Validator coverage for invalid polygons, cycles, missing anchors/references,
  lot/context escape, unsupported/floating objects, unintended intersections,
  clearance failures, incoherent joins, and invalid partial scenes.
- Structured validation evidence with seed/profile/revisions, involved IDs, and
  relevant numeric values.

Acceptance:

- [x] One mutation test per reason proves the intended failure and no Genesis or
  policy consumer receives a partial scene.
- [x] All current fixed scenes either compile validly or move to an explicit
  capability-manifest unsupported case; none are silently flattened.
- [x] Repository search confirms generic spatial/materialization logic does not
  branch on semantic object kind.
- [x] `tests/general/test_scene_composition_validation.py`, current M8 tests, and
  `just check` pass.

Artifacts: composition mutation and fail-before-Genesis evidence in
[`tests/general/test_scene_composition_validation.py`](../../../tests/general/test_scene_composition_validation.py),
digest-bound review records in
[`docs/evaluations/milestone-8/current/visual-reviews`](../../evaluations/milestone-8/current/visual-reviews),
and refreshed qualification evidence in
[`docs/evaluations/milestone-8/qh-1-qualification-result.json`](../../evaluations/milestone-8/qh-1-qualification-result.json),
merged in [PR #51](https://github.com/MRiabov/robot_cleaner/pull/51).

## Workstream 2: Site, Garden, Access, And Business Task Grammar

### SITE-1 — Region Tree And Derived Relationships

Complexity: `L`
Depends on: `CMP-3`

Deliver:

- Rooted front/side/rear region trees with bounded polygon subdivision,
  containment, elevation bands, surface/material, traversability, contents, and
  deliberate connection anchors.
- Geometry-derived adjacency, shared boundary, visibility, and ordinary
  connectivity; these are not manually duplicated in the input tree.

Acceptance:

- [x] Property tests generate at least 10,000 bounded region trees across valid
  and invalid cases with stable results.
- [x] Derived adjacency/connectivity matches independent fixtures for nested,
  touching, separated, multi-level, and deliberately gated regions.
- [x] Region cycles, overlaps forbidden by the capability manifest, disconnected
  required anchors, and invalid polygons fail with named reasons.
- [x] `tests/general/test_residential_region_tree.py` and `just check` pass.

Artifacts: deterministic 10,000-case region-tree property coverage and fixed
derived-relationship/mutation evidence in
[`tests/general/test_residential_region_tree.py`](../../../tests/general/test_residential_region_tree.py),
merged in [PR #53](https://github.com/MRiabov/robot_cleaner/pull/53).

### SITE-2 — Lot, House, Street, And Neighbourhood Topology

Complexity: `L`
Depends on: `SITE-1`, `CMP-2`

Deliver:

- Independently sampled lot width/depth, setback, house placement/form, corner
  condition, street/footpath/verge/kerb relationship, adjacent lots/buildings,
  boundaries, drives, gates, and public/customer/neighbour ownership.
- Settlement families: terrace, semi-detached, detached, and bungalow. Dublin
  and Tralee are reference portfolios, not the only topology choices.

Acceptance:

- [x] At least 100 seeds per settlement family yield valid scenes and more than
  one value for every supported independent topology axis.
- [x] Lot, stay-region, no-go-region, approach, and neighbourhood signatures are
  not constant across the portfolio unless the capability manifest declares the
  axis fixed with rationale.
- [x] Public road/footpath and neighbour properties never enter autonomous
  authority or contribute target panes.
- [x] `tests/general/test_residential_site_topology.py` and `just check` pass.

Artifacts: deterministic four-family, 100-seed topology and authority-boundary
evidence in
[`tests/general/test_residential_site_topology.py`](../../../tests/general/test_residential_site_topology.py),
and refreshed digest-bound review records in
[`docs/evaluations/milestone-8/current/visual-reviews`](../../evaluations/milestone-8/current/visual-reviews),
merged in [PR #55](https://github.com/MRiabov/robot_cleaner/pull/55).

### SITE-3 — Garden, Surface, Structure, Vegetation, And Clutter Composition

Complexity: `L`
Depends on: `SITE-1`, `AST-2` for final asset leaves; primitive fixtures allowed
for the first dependent PR

Deliver:

- Front/side/rear combinations of lawn, bed/soil, path, drive, patio, deck,
  compact/loose gravel, dirt, mud-risk, planted exclusion, retaining zone, and
  water exclusion.
- Bounded structures and contents: shed, greenhouse, conservatory, pergola,
  raised bed, wall/fence/hedge, clothesline, storage/compost, trees, shrubs,
  utilities, and ordinary clutter.
- Content placement derived from supporting regions and clearance rules.

Acceptance:

- [x] A 100-seed-per-family report shows complete pairwise coverage for every
  compatible declared region type × material × elevation band × connection type
  × content category; incompatible pairs are explicit exclusions.
- [x] Every placed object has an owning region/support surface and passes float,
  embedment, boundary, and clearance validation.
- [x] Required access cannot be accidentally blocked; deliberate blockage has a
  scenario expectation and recovery contract.
- [x] `tests/general/test_residential_garden_composition.py` and `just check` pass.

Artifacts: deterministic four-family 100-seed region/material/content evidence
and failure-path coverage in
[`tests/general/test_residential_garden_composition.py`](../../../tests/general/test_residential_garden_composition.py),
the refreshed compiled-scene qualification result in
[`docs/evaluations/milestone-8/qh-1-qualification-result.json`](../../evaluations/milestone-8/qh-1-qualification-result.json),
and digest-bound visual review records in
[`docs/evaluations/milestone-8/current/visual-reviews`](../../evaluations/milestone-8/current/visual-reviews),
merged in [PR #58](https://github.com/MRiabov/robot_cleaner/pull/58).

### SITE-4 — Task Oracle, Routes, Base Poses, And Metric Denominators

Complexity: `L`
Depends on: `SITE-2`, `SITE-3`, `TER-4`, `WIN-4`

Deliver:

- Immutable task oracle with start/safe-completion poses, target windows/panes,
  work region, route candidates, approach/base poses, terrain/support evidence,
  stabilizer/mast-clearance evidence, protected objects, water/hose mode, and
  expected reachable/manual/skip/intervention outcomes.
- Eligibility, required, expected-manual, skipped, and geometric-coverage
  denominators used unchanged by M20-M21.
- Reachability derived from evidence; remove manual pane booleans as authority.

Acceptance:

- [ ] Every nominal business scene has at least two target windows, four
  cleanable panes, two justified base/approach poses, and an in-region route from
  start through required work to safe completion.
- [ ] Multi-storey nominal scenes target more than one height band; declared
  bungalows are exempt.
- [ ] Every exception target has exactly one primary stable outcome plus evidence;
  safe retreat exists or no-turnaround recovery is explicit.
- [ ] Metric denominators reconcile exactly and cannot count an unsupported or
  manual pane as an autonomous policy failure/success accidentally.
- [ ] `tests/general/test_residential_task_oracle.py` and `just check` pass.

### SITE-5 — Hose And Tank-Reserve Access Cases

Complexity: `M`
Depends on: `SITE-4`

Deliver:

- Vehicle water-source anchor, hose route/corridor, length budget, protected
  snag/bend/door/gate/kerb obstacles, and tank-reserve mode semantics.
- Expected water-access outcome in each task oracle without fluid simulation.

Acceptance:

- [ ] Fixed cases cover valid vehicle hose, hose too short, snag-prone route,
  gate/door conflict, rear work requiring tank reserve, and insufficient reserve.
- [ ] Hose geometry participates in route/protected-object clearance where the
  task declares it present.
- [ ] Water-mode and expected-exhaustion inputs are sufficient for the paper's
  job-completion comparison and M20-M21 use the same IDs.
- [ ] `tests/general/test_residential_water_access.py` and `just check` pass.

## Workstream 3: Window Assembly And Cleanability

### WIN-1 — Window Graph, Pane Geometry, And Ownership

Complexity: `L`
Depends on: `CMP-3`, `QH-1`

Deliver:

- Bounded opening/frame/member/pane/reveal/sill/obstruction graph with stable
  local identities and single ownership.
- Exact pane-local 2D boundary, site transform, outward normal, approach vector,
  facade/window ownership, and cleanability state for every pane.
- Rectangular opening and subdivision support migrated from current windows.

Acceptance:

- [ ] Graph cycles, overlapping cells, uncovered/overcovered opening area,
  invalid normals/transforms, missing owners, and duplicate IDs fail explicitly.
- [ ] Pane boundaries transformed to site coordinates agree with compiled frame
  apertures within `1e-6 m` on numeric fixtures.
- [ ] Current rectangular scenes preserve IDs or publish a deterministic migration
  map consumed by job fixtures.
- [ ] `tests/general/test_window_assembly_graph.py` and `just check` pass.

### WIN-2 — Shape And Subdivision Grammar

Complexity: `L`
Depends on: `WIN-1`

Deliver:

- Supported rectangular, arched/segmental, circular/elliptical,
  triangular/gable, trapezoidal/polygonal boundaries and documented complexity
  limits.
- Grid, unequal, transom/fanlight, picture-with-surrounding-cells, and irregular
  bounded subdivisions.

Acceptance:

- [ ] Area/containment fixtures prove panes partition the supported opening after
  accounting for physical members within recorded tolerance.
- [ ] Non-representable/over-complex cases return `UNSUPPORTED_WINDOW_GEOMETRY`;
  they never become rectangles silently.
- [ ] Capability matrix covers every supported shape/subdivision and all
  compatible pairs.
- [ ] `tests/general/test_window_shape_grammar.py` and `just check` pass.

### WIN-3 — Projection, Multi-Plane, Operation, And Glazing State

Complexity: `L`
Depends on: `WIN-2`, `GEO-2`

Deliver:

- Reveal/recess/projection, box/angled/bow bay, oriel/corner, porch,
  conservatory, door glazing, dormer/clerestory, and above-extension assemblies.
- Fixed/open casement states, swept member envelope computed from supported CAD-
  like geometry, and glazing/perception treatments including frosted,
  reflective, curtained, screened, barred, broken, and covered.

Acceptance:

- [ ] Multi-plane panes preserve separate transforms/normals and do not collapse
  into one facade plane.
- [ ] Open-member collision envelope agrees with sampled poses within the
  versioned tolerance and changes approach/cleanability where required.
- [ ] Visual glazing treatment never changes collision/cleanability unless its
  physical class declares exterior geometry.
- [ ] `tests/general/test_window_projection_and_state.py` and `just check` pass.

### WIN-4 — Decorative Members And Cleanable Islands

Complexity: `L`
Depends on: `WIN-2`, `WIN-3`

Deliver:

- True divided lights, exterior applied/bonded/removable strips, between-glass
  strips, and printed grids as distinct physical classes.
- Cleaning-head footprint/clearance expansion, resulting cleanable islands,
  excluded regions, and narrow-residual outcome.

Acceptance:

- [ ] Exterior and true-divided fixtures split/exclude paths; between-glass and
  printed fixtures do not create exterior collision.
- [ ] Planned coverage never crosses a physical member after clearance expansion.
- [ ] Islands narrower than the configured head footprint produce stable skip or
  manual-review outcomes.
- [ ] `tests/general/test_window_cleanable_regions.py` plus cleaning-policy
  integration tests and `just check` pass.

### WIN-5 — Window Diversity And Policy Qualification

Complexity: `M`
Depends on: `WIN-4`

Deliver:

- Generated/property matrix across shape, subdivision, operation,
  projection/reveal, glazing, state, elevation, obstruction, and cleanability.
- Overview, facade-normal, oblique, and cleaning-head artifacts with boundary,
  member, pane-ID, normal, approach, clearance, island, and exclusion overlays.

Acceptance:

- [ ] Complete pairwise coverage for every compatible declared axis value;
  explicit exclusions account for every absent pair.
- [ ] Fixed clean, skip, unsupported, open/obstructed, non-rectangular, and
  multi-plane cases execute the expected deterministic policy outcome.
- [ ] Every window checklist item links to capability, test, seed/ID, and artifact
  or approved deferral.
- [ ] Window suite and `just check` pass.

## Workstream 4: Terrain And Stability Evidence

### TER-1 — Genesis Terrain Profile Request And Realization Boundary

Complexity: `L`
Depends on: `GEO-3`, `SITE-1`

Deliver:

- Simulator-neutral residential terrain profile requests mapped by the Genesis
  adapter to version-pinned `gs.morphs.Terrain` families/parameters.
- Remove the repository sine-based lawn relief generator after parity fixtures
  migrate.
- Manifest records request, realized height-field digest, scales, origin, Genesis
  version/backend, and deterministic generation inputs.

Acceptance:

- [ ] Same request/seed/version yields the same neutral realized digest.
- [ ] Policy/generator modules do not import Genesis.
- [ ] Grass/lawn relief comes from the selected Genesis terrain facility rather
  than a competing hand-authored algorithm.
- [ ] `tests/genesis/test_residential_terrain_profiles.py` and `just check` pass.

### TER-2 — Terrain Queries And Surface Ownership

Complexity: `L`
Depends on: `TER-1`, `GEO-3`

Deliver:

- Height, normal, grade/cross-slope, roughness, material/surface ownership,
  confidence, drive suitability, and stabilizer suitability queries at wheel/
  foot scale.
- Hard, loose, and soft-risk surface families with conservative semantics.

Acceptance:

- [ ] Fixed flat, slope, cross-slope, root/rut/depression, camber, rough gravel/
  dirt, grass, and mixed-edge fixtures have independently computed expected
  results and tolerances.
- [ ] Querying outside realized support or below resolution fails explicitly.
- [ ] Material/appearance alone never authorizes support.
- [ ] `tests/general/test_residential_terrain_queries.py` and `just check` pass.

### TER-3 — Structural Terrain Joins And Resolution Limits

Complexity: `L`
Depends on: `TER-2`, `CMP-2`

Deliver:

- Explicit steps, kerbs, retaining faces, drains, lightwells, and other
  non-heightfield geometry joined through anchors.
- Resolution/capability rules for inflation, explicit geometry, or rejection.

Acceptance:

- [ ] Fixed joins contain no crack, unintended overlap, false ramp, or unsupported
  floating edge beyond recorded tolerance.
- [ ] Sub-grid hazards are conservatively inflated or rejected with a reason.
- [ ] An intentionally multi-valued unsupported topology fails instead of being
  flattened.
- [ ] `tests/general/test_residential_terrain_joins.py`, Genesis contact fixtures,
  and `just check` pass.

### TER-4 — Route, Base, Stabilizer, And Stability Decisions

Complexity: `L`
Depends on: `TER-2`, `TER-3`, M4 stability contract

Deliver:

- Wheel/stabilizer support sampling for every candidate route/base pose.
- Separate drive and mast-operation outcomes with structured evidence and M4
  stability assessment inputs.

Acceptance:

- [ ] Fixed scenes cover slow-valid lawn, driveable-but-no-mast slope, root-
  changed support, rough gravel/dirt, cambered driveway, mixed hard/soft partial
  support, and no-valid-base cases.
- [ ] Missing/floating contacts, excessive grade, unsuitable/uncertain support,
  invalid stabilizer reach, or insufficient stability margin fail closed.
- [ ] At least one fixed case changes authorization relative to a planar
  approximation and records why.
- [ ] Terrain/stability integration tests and `just check` pass.

### TER-5 — Genesis Agreement, Resolution Cost, And Beyond-Rigid Decision

Complexity: `L`
Depends on: `TER-4`

Deliver:

- Neutral-versus-Genesis height/contact/chassis-attitude/support comparison.
- Height-field resolution benchmark.
- Equivalent rigid Terrain versus supported localized MPM/FEM/PBD comparison,
  recording coupling, timestep/substeps, domain/resolution, determinism, memory,
  build/step cost, and authorization effect.

Acceptance:

- [ ] Neutral queries and Genesis observations agree within checked-in numeric
  tolerances across the fixed terrain suite.
- [ ] Resolution limits and regression budgets are numeric and enforced.
- [ ] Soft profile is selected only if it changes a required stability/
  authorization result reproducibly within its recorded budget; otherwise the
  rigid profile remains and the result is documented. No custom solver is added.
- [ ] Terrain checklist, benchmark, and `just check` pass.

## Workstream 5: Imported Assets

Asset acquisition and distribution follow [Decision
0005](../../decisions/0005-m8-cc0-asset-sourcing-and-distribution.md). Poly Haven
and the other providers are upstream sources; the project-owned pinned Hugging
Face dataset is the processed delivery pack, not an official or complete mirror.

### AST-0 — Curated CC0 Source Pack And Pinned Distribution

Complexity: `M`
Depends on: `QH-1`

Deliver:

- A selective upstream acquisition manifest. Poly Haven is the primary CC0
  source for high-quality PoC models, vegetation, materials, and HDRIs;
  ambientCG supplements residential PBR surfaces; individually verified CC0
  Blendkit/Sketchfab assets or project-authored generic unbranded models fill
  vehicle, bicycle, and prop gaps.
- A source allowlist that defaults external assets to CC0 and rejects unknown,
  royalty-free, attribution, share-alike, non-commercial, no-derivatives, and
  editorial entries from the redistributable M8 pack.
- Reasonable selective Poly Haven API acquisition for the current non-commercial
  M8 phase. The tool downloads only manifest-named assets and cannot bulk-mirror
  the upstream library.
- A locally buildable Hugging Face dataset bundle with the layout, license
  records, factual provenance, and hashes defined by Decision 0005.
- `just fetch-m8-assets` using a configured public project-owned Hugging Face
  dataset ID, immutable commit revision, allowlisted paths, expected SHA-256
  hashes, and reusable offline cache. Tiny always-on test fixtures remain in Git.

Acceptance:

- [ ] The curated source plan covers `15-30` required model families, `16-24`
  residential material families, and exactly three environment-lighting
  families; every external entry is individually verified CC0 or rejected.
- [ ] The compressed processed dataset is at most `1 GiB`, and each added family
  maps to a required fixed scene, coverage predicate, or review need.
- [ ] Acquisition tests prove that unlisted assets, a full-catalog request,
  changed source hashes, and disallowed/unknown licenses fail before download or
  preparation.
- [ ] The public project Hugging Face dataset is published once owner credentials
  and namespace are available; its immutable revision and file hashes are pinned
  in the repository asset lock. Fetching by a moving branch is rejected.
- [ ] Two clean-cache fetches of the pinned revision produce identical manifests
  and file hashes; offline reuse performs no network request.
- [ ] Missing Hugging Face credentials may defer only the external publication
  write. It cannot mark AST-0 complete or substitute an unpinned local directory;
  the blocking report names the publishable bundle digest and required owner
  action.
- [ ] `tests/general/test_m8_asset_acquisition.py`, fetch-command integration
  tests, and `just check` pass.

Artifacts: source-selection manifest, license records, local bundle manifest,
published dataset URL/revision, repository asset lock, fetch report, and fixed
asset contact sheet.

### AST-1 — Catalog, Provenance, And Deterministic Preparation

Complexity: `M`
Depends on: `AST-0`, `GEO-2`, `QH-1`

Deliver:

- Versioned asset catalog with source URI/origin, license, allowed use,
  source/derived hashes, units, orientation, origin, material references, LODs,
  anchors, and interaction eligibility.
- One deterministic normalization/decimation pipeline.
- GLB render LODs, deterministic texture resizing/channel preparation, and the
  configured Hugging Face asset-lock identity carried into derived records.
- Asset-family runtime ceilings from Decision 0005: rendered-and-collidable
  active-property car/van `12k`, bicycle `5k`, large prop `3k`, small clutter
  `1k`, and vegetation `8k` triangles; distant visual-only equivalents use
  `3k/1k/800/300/2k-or-billboard`. These are maxima; the pipeline selects the
  smallest visually and collision-behavior-accepted output.

Acceptance:

- [ ] Reprocessing unchanged fixtures yields identical transforms and hashes.
- [ ] Unknown/incompatible license, unit, orientation, or missing provenance
  rejects realistic-review use.
- [ ] Adding a fixture requires catalog/source data only, not semantic-kind code.
- [ ] Foreground textures default to at most `1024 px` per dimension and ordinary
  or distant textures to `512 px` or less; a larger exception requires a measured
  visual defect and a catalog-specific budget.
- [ ] Source triangle count exceeds or equals every derived LOD count, LOD counts
  are monotonic, and each output stays under its family ceiling unless its
  digest-bound visual review plus renderer/collision budgets approve a catalog
  exception.
- [ ] Source meshes are never loaded by Genesis. A collidable imported object
  defaults to its decimated runtime GLB for both rendering and collision so
  policy contact/fall/stuck failures remain physically observable.
- [ ] Asset-pipeline tests and `just check` pass.

### AST-2 — Runtime Collision Meshes And Optional Coarse Proxies

Complexity: `L`
Depends on: `AST-1`, `GEO-2`

Deliver:

- Bounds derived from processed mesh geometry.
- Explicit catalog selection of `runtime_mesh`, `proxy`, or `none` collision
  representation by interaction role and measured cost/behavior.
- Data-selected box/capsule/cylinder/convex-hull/low-count convex-decomposition
  proxies with fit evidence and complexity limits when a separate proxy is
  justified. Diagnostic overlays show the active collision representation.

Acceptance:

- [ ] `STATIC_COLLIDABLE` and collision-relevant `DYNAMIC_RIGID` imports default
  to `runtime_mesh`: the selected decimated GLB renders and collides, and injected
  policy failures generate contact rather than passing through the obstacle.
- [ ] When measured cost or unreliable mesh collision selects `proxy`, it
  conservatively contains the collision-relevant fixture mesh within recorded
  fit tolerance; underfit fails and the visible GLB remains rendered.
- [ ] When `proxy` is selected, ordinary clutter uses one primitive/hull with at
  most `32` vertices by default and no more than four primitives with recorded
  need; a car/van uses no more than eight primitives or four hulls of at most
  `32` vertices each; bicycle/tool/bin/furniture defaults to two primitives and
  may use four only with recorded clearance evidence.
- [ ] Reachable/protected leaves require either accepted runtime-mesh collision
  or a proxy; provably unreachable context omits physics through the interaction-
  role gate.
- [ ] No high-detail source collision or asset-specific Genesis/proxy branch
  exists for ordinary clutter.
- [ ] `KINEMATIC_VISUAL` imports have zero collision shapes, contact/constraint
  state, or invisible proxy entities.
- [ ] Tests reject a source mesh loaded at runtime, a collidable object configured
  with `none`, a visual-only object configured with mesh/proxy collision, an
  over-budget runtime collision mesh, and an over-complex optional proxy.
- [ ] Asset-proxy tests and `just check` pass.

### AST-3 — Required Residential Asset Fixtures

Complexity: `L`
Depends on: `AST-2`

Deliver:

- Licensed low-resolution car/van, shovel, tyre, bench, bin, tool, toy, garden-
  furniture, bicycle, pot/planter, hose/cable, and representative vegetation/
  street-furniture assets.
- Normalized render LODs, coarse proxies where required, provenance, and review
  renders for each.

Acceptance:

- [ ] Every required fixture passes AST-1/2 automatically and maps to at least one
  fixed scene with semantic ID and owning region.
- [ ] Entity/triangle/texture/proxy budgets are numeric in the catalog and fail
  over-budget inputs.
- [ ] Primitive placeholders are not used in `review`/`perception_eval` for these
  catalog families unless visibly labelled unsupported/debug.
- [ ] Asset fixture suite and `just check` pass.

## Workstream 6: Realistic Rendering

### REN-1 — Neutral Visual, Surface, Texture, LOD, Camera, And Lighting Contracts

Complexity: `L`
Depends on: `AST-2`, `WIN-2`, `TER-2`

Deliver:

- Versioned visual asset, surface/texture, UV transform, mesh LOD/HLOD, renderer,
  lighting/weathering, and camera-profile contracts separate from collision,
  physical material, traversability, and cleanability.
- Deterministic `ci_fast`, `review`, and `perception_eval` profile selection.

Acceptance:

- [ ] Changing visual profile leaves scene semantic IDs, task oracle, collision,
  terrain support, and cleanability digests unchanged.
- [ ] Every visual selection and asset hash is recorded and reproducible.
- [ ] Incompatible renderer/profile/surface combinations fail explicitly.
- [ ] Rendering-contract tests and `just check` pass.

### REN-2 — Residential Surfaces, Glass, And Lighting

Complexity: `L`
Depends on: `REN-1`, `AST-3`

Deliver:

- Low-resolution realistic surfaces/textures for required facade, roof, frame,
  glass, hard/loose/soft ground, wall/fence, vegetation, vehicle, and clutter
  families.
- Glass/reflection and seeded lighting/weathering variations supported by the
  selected Genesis backend.

Acceptance:

- [ ] Fixed material-family scenes show correct scale/UV orientation and no
  missing surface fallback in review profiles.
- [ ] Glass remains semantically separate and task-visible under fixed lighting
  variants; unsupported renderer effects are recorded, not imitated as physics.
- [ ] Asset licenses/provenance close before the surface can pass.
- [ ] Rendering integration tests and `just check` pass.

### REN-3 — Diagnostic Views And Human Review Record

Complexity: `M`
Depends on: `REN-2`

Deliver:

- Overview, facade-normal, oblique, robot, cleaning-head, side-access, and
  backyard cameras.
- Supported RGB, depth, normal, semantic, collision-role, cleanability, LOD, and
  asset-provenance diagnostic views.
- Review checklist and machine-readable disposition for floating/intersection,
  scale, seam/stretching, normal, glass/transparency, repetition, LOD, missing
  surface, and lighting defects.

Acceptance:

- [ ] Every fixed review scene produces every supported view; unsupported backend
  output is explicit and cannot count as pass.
- [ ] A fixture with each deliberate visual defect fails or records an unresolved
  review disposition.
- [ ] Contact-sheet regeneration is deterministic within recorded image tolerance.
- [ ] Rendering artifact tests and `just check` pass.

### REN-4 — Numeric Performance Budgets

Complexity: `M`
Depends on: `REN-3`

Deliver:

- Named reference runner specification.
- Cold/warm build, first render, steady render, step, peak memory, entity,
  triangle, and texture-memory benchmarks for every renderer profile.
- Checked-in numeric budgets and deterministic failure behavior.

Acceptance:

- [ ] Baseline uses at least 10 warm measurements per fixed scene; provisional
  regression budget is the measured p95 multiplied by `1.25`, recorded as a
  concrete value. Any stricter existing business/CI limit wins.
- [ ] CI fails rather than silently lowering LOD/resolution when a budget is
  exceeded.
- [ ] Lowering visual LOD cannot change task/collision/cleanability outcomes.
- [ ] Rendering benchmark and `just check` pass.

## Workstream 7: Visual-Only Neighbourhood Context

### CTX-1 — Conservative Interaction Envelopes And Promotion

Complexity: `L`
Depends on: `SITE-4`, `AST-2`

Deliver:

- A simulator-neutral 3D `task_interaction_region`: the conservative union of
  stay/boundary uncertainty, drive, stabilizer, mast/head/tool, hose, fault,
  recovery, manual-transit, and registered collision/contact/sensor-physics
  envelopes derived from task and robot geometry.
- Deterministic visual-only acceptance, rejection, or promotion with IDs/reasons.
- Partitioning or conservative collidable retention for meshes/terrain patches
  that cross the task-region boundary.

Acceptance:

- [ ] Boundary fixtures cover objects just outside, touching, and inside every
  envelope type.
- [ ] Every object entirely outside the task interaction region is
  `KINEMATIC_VISUAL`; every touching/inside object is collidable or dynamic.
  Boundary-spanning geometry is partitioned or remains collidable.
- [ ] Inside objects are promoted/rebuilt before Genesis or before an expanded
  task region authorizes motion; no task-relevant obstacle lacks collision.
- [ ] The validation report's promotion list and reason evidence are populated.
- [ ] The generated task interaction region contains every registered physical
  query and normal/fault/recovery swept volume; an omitted envelope fails.
- [ ] Context-role tests and `just check` pass.

### CTX-2 — Genesis Semantics And All-Rigid/Tiered Cost Benchmark

Complexity: `M`
Depends on: `CTX-1`, `REN-4`

Deliver:

- Genesis evidence that visual-only entities render and retain semantic truth but
  add no rigid collision/contact/constraint state; raycaster behavior recorded.
- Equivalent all-rigid versus tiered benchmark.
- Deterministic simulation-time visual animation for selected external trees,
  vegetation, distant vehicles, lights, or materials without rigid dynamics.

Acceptance:

- [ ] Task-relevant collision, policy, safety, and expected raycast outcomes are
  identical between variants.
- [ ] Static and minorly animated external context remains outside the task
  interaction region for its complete visual swept volume and contributes zero
  rigid collision/contact/constraint state.
- [ ] A visual trajectory touching the task region is rejected or reclassified as
  a collidable task scenario object before motion begins.
- [ ] Entity/geometry counts, memory, build, reset, step, and render costs are
  recorded and tiering reduces at least one material cost without increasing
  another beyond its budget.
- [ ] Benchmark and `just check` pass.

## Workstream 8: Deterministic Occupied-Site Changes

### DYN-1 — Simulation-Time Scene Event Contract

Complexity: `M`
Depends on: `SITE-4`, `AST-2`

Deliver:

- Typed fixed-seed events for supported door/gate state, vehicle/bin pose, and
  vegetation/clutter visibility/clearance changes at simulation timestamps.
- Stable semantic identity and event/result logs.

Acceptance:

- [ ] Replay produces the same event order, object states, digests, and timestamps.
- [ ] Wall-clock time and iteration-order accidents cannot change outcomes.
- [ ] Unsupported mutation fails without partially changing the scene.
- [ ] Dynamic-scene contract tests and `just check` pass.

### DYN-2 — Evidence Invalidation And Expected Replanning Outcomes

Complexity: `M`
Depends on: `DYN-1`

Deliver:

- Invalidate affected route, base, reachability, visibility, or clearance
  evidence after an event.
- Expected replan, skip, stop, or intervention outcome in the task oracle.

Acceptance:

- [ ] Fixed cases cover gate/door closure, vehicle/bin blocking a prior route or
  base, and vegetation/clutter changing target visibility/clearance.
- [ ] Stale pre-event evidence cannot authorize action.
- [ ] Replan/outcome is deterministic and never expands the site boundary.
- [ ] Dynamic policy integration tests and `just check` pass.

## Workstream 9: Reference And Business Qualification

### QUAL-1 — Dublin Per-Image Closure

Complexity: `L`
Depends on: `CMP-3`, `SITE-5`, `WIN-5`, `TER-5`, `AST-3`, `REN-4`, `CTX-2`,
`DYN-2`

Deliver and accept:

- [ ] Every unchecked Dublin item links to capability ID, derived predicate,
  fixed seed/profile, matching semantic IDs, deterministic test, and review
  artifact, or an approved deferral.
- [ ] Fixed scenes include raised-basement terrace, zero-setback bay frontage,
  occupied shallow drive, high-wall narrow gate, dense hedge, and mixed lawn/
  driveway row with the task effects described in the reference decomposition.
- [ ] `just evaluate-procedural-environments` passes the Dublin subset.

### QUAL-2 — Tralee Per-Image Closure

Complexity: `L`
Depends on: `CMP-3`, `SITE-5`, `WIN-5`, `TER-5`, `AST-3`, `REN-4`, `CTX-2`,
`DYN-2`

Deliver and accept:

- [ ] Every unchecked Tralee item has the same capability/predicate/seed/ID/test/
  artifact or approved-deferral chain.
- [ ] Fixed scenes include mature-tree gravel lot, adjacent occupied drives, wide
  gated semi, car-occluded hardstanding, multi-glazed bungalow, hedge-partitioned
  bungalow, and topiary-dense pedestrian gate with task effects.
- [ ] `just evaluate-procedural-environments` passes the Tralee subset.

### QUAL-3 — Backyard Checklist Closure

Complexity: `L`
Depends on: `SITE-5`, `TER-5`, `WIN-5`, `AST-3`, `REN-4`, `DYN-2`

Deliver and accept:

- [ ] Fixed cases cover reverse-only narrow side access, split levels, rear
  extension/conservatory, family clutter, utility/outbuilding density, mature-
  tree soft-risk ground with no base pose, and shared/rear-lane boundary.
- [ ] Every backyard checklist item has the capability/predicate/seed/ID/test/
  artifact or approved-deferral chain.
- [ ] Absence of photographic backyard evidence remains visible as an evaluation
  limitation and does not invalidate owner-declared functional coverage.
- [ ] `just evaluate-procedural-environments` passes the backyard subset.

### QUAL-4 — Neutral, Genesis, And 12-Scene Business Handoff Suites

Complexity: `L`
Depends on: `QUAL-1`, `QUAL-2`, `QUAL-3`, all completion batches

Deliver:

- Neutral property suite: at least 100 seeds for each terrace, semi-detached,
  detached, and bungalow family.
- Minimal fixed Genesis suite covering every geometry form, interaction role,
  terrain family, renderer profile, and dynamic mechanism.
- At least 12 immutable business scenes spanning terrace, semi, detached,
  bungalow, front-only, side/rear access, narrow gate, split level, soft-risk
  ground, vehicle occlusion, dense clutter, hose/tank distinction, and dynamic
  blockage. A scene may cover multiple strata, but all strata need two scenes so
  no result depends on one example.
- M20-M21 handoff manifest containing disjoint training, development,
  validation, future-qualification, and challenge reservations; immutable
  scene/task digests; eligibility and strata; and metric fields for job
  completion, unfinished panes, falls/unsafe support, property contact, terrain,
  autonomous travel, interventions, water exhaustion, latency, and simulated
  completion time.
- At least 100 unique completion-eligible validation job manifests and at least
  100 separate future-qualification manifests, each with at least 20 eligible
  attempts for every mandatory PRD stratum, plus a separately identified
  safety/recovery challenge suite. A job may cover multiple strata; manifests
  are selected without model or policy results.

Acceptance:

- [ ] Every neutral scene validates and regenerates identically; expected-invalid
  mutations cover every registered validation reason.
- [ ] Compatible window and site/garden axes meet complete pairwise coverage;
  capability exclusions account for every missing pair.
- [ ] Every Genesis scene resets, steps, renders, preserves semantic/task IDs,
  and meets numeric budgets.
- [ ] Every business task oracle reconciles its denominators and expected
  outcomes; M20-M21 can load it without adapters or hand-authored corrections.
- [ ] Qualification manifests meet `ENV-011`, have unique site/task digests,
  contain no train/development/validation overlap, and remain sealable from
  candidate-policy outcomes.
- [ ] `just evaluate-procedural-environments` and `just check` pass.

## M8-FINAL — Milestone Acceptance And Merge

Complexity: `M`
Depends on: `QUAL-4`

Deliver:

- Final qualification summary with generator, asset, capability, terrain,
  visual, renderer, benchmark, Genesis, and software revisions.
- Per-scene manifests, validation evidence, task oracles, expected outcomes,
  coverage matrix, pairwise report, reason-coverage report, performance report,
  diagnostic/contact-sheet index, and M20-M21 handoff manifest.
- Updated canonical docs and tracker with no unchecked required item unless it
  has an approved deferral that the PRD/milestone permits.

Final acceptance:

- [ ] `just check` passes.
- [ ] `just evaluate-procedural-environments` passes all four suites with zero
  failed, missing, or unexpected unsupported/deferred requirements.
- [ ] Product requirements `ENV-001` through `ENV-011` pass with linked evidence.
- [ ] Every Dublin, Tralee, backyard, window, terrain, rendering, visual-context,
  asset, composition, dynamic-site, and business-task requirement is traceable
  to capability, predicate, test, seed/ID, and artifact or allowed deferral.
- [ ] Review confirms the milestone does not claim photorealism, physical
  readiness, calibrated soil/turf, real cleaning quality, or sim-to-real transfer.
- [ ] The final ready PR passes required GitHub checks and is merged to `main`.

Only after all five final boxes are checked may M8 be described as complete.

## Required Artifact Layout

The qualification implementation uses these stable paths so a coding agent does
not invent a new evidence layout per batch:

```text
docs/evaluations/milestone-8/current/
├── README.md
├── qualification-summary.json
├── capability-manifest.json
├── coverage-matrix.json
├── pairwise-coverage.json
├── validation-reason-coverage.json
├── business-job-suite.json
├── genesis-qualification.json
├── performance-budgets.json
├── benchmark-summary.json
├── artifact-index.json
├── visual-reviews/
│   └── <review-unit-id>.json
└── contact-sheets/
    └── <review-unit-or-scene-id>.png
```

Bulk reproducible per-seed manifests and raw renders are written beneath
`artifacts/milestone-8/<qualification-input-digest>/` and are not committed
unless repository artifact policy explicitly permits them. The checked-in
artifact index records their digests and regeneration command. Fixed reference,
business-scene, diagnostic, and visual-review evidence needed for human review
is curated under `docs/evaluations/milestone-8/current/`. Replacing `current`
requires one atomic evidence PR; a partial mixture of revisions fails digest
validation.
