# Milestone 8 Procedural Environment Implementation Audit

Status: Active gap-closure plan
Audited revision: `bb221fe`
Date: 2026-07-12
Owner: Maksym Riabov

## Verdict

The repository contains a useful M8 foundation, but M8 is not complete and must
not be described as accepted. The current implementation proves that a seeded
neutral scene can be assembled from primitive geometry, validated by a small
set of checks, materialized in Genesis, stepped, and rendered. It does not yet
prove that the named profiles represent their declared residential conditions,
that the generated sites support commercially meaningful window-cleaning jobs,
or that the open-ended house, window, garden, terrain, asset, and rendering
requirements are implemented.

This audit turns those gaps into executable acceptance work. The paper is a
useful source for task metrics and environmental challenges, while the PRD and
M8 task own the product outcome and delivery scope.

## Evidence Reviewed

- Product requirements and M8 implementation plan.
- Simulation architecture and Decision 0004.
- Dublin, Tralee, backyard, window, terrain, rendering, and visual-only-context
  requirements.
- `docs/paper/window-cleaner-paper.tex`, especially its practical challenges
  and evaluation metrics.
- The procedural environment domain models, generator, house-shell builder,
  Genesis adapter, review renderer, CLI, and M8 tests.
- A deterministic inventory of all 19 fixed profiles at seeds `0`, `1`, `2`,
  and `3`.

## Implemented Foundation

The current implementation is concentrated in:

- [`domain/procedural_environment.py`](../../src/robot_cleaner/domain/procedural_environment.py):
  neutral models, semantic enums, geometry primitives, and validation outcomes;
- [`policy/procedural_environment.py`](../../src/robot_cleaner/policy/procedural_environment.py):
  fixed profiles, scene assembly, basic validation, and the hand-authored height
  field;
- [`policy/residential_architecture.py`](../../src/robot_cleaner/policy/residential_architecture.py):
  house and neighbour shell construction;
- [`simulation/genesis/procedural.py`](../../src/robot_cleaner/simulation/genesis/procedural.py):
  Genesis materialization and perspective review rendering;
- [`simulation/procedural_review.py`](../../src/robot_cleaner/simulation/procedural_review.py):
  top-down debug render and declared-tag CSV; and
- [`tests/general/test_procedural_environment.py`](../../tests/general/test_procedural_environment.py)
  plus [`tests/genesis/test_procedural_environment.py`](../../tests/genesis/test_procedural_environment.py):
  current neutral and Genesis test evidence.

| Area | Current evidence | Status |
| --- | --- | --- |
| Neutral scene boundary | Frozen, strict Pydantic scene, terrain, object, difficulty, and validation-report models. | Foundation implemented |
| Reproducibility | Explicit seed and revisions; equality test regenerates one scene twice. | Partially implemented |
| Basic architecture | Metric house shell with facade apertures, frames, sills, doors, pitched roof members, gables, chimney, gutter, downpipe, steps, optional porch/bay/conservatory. | Partially implemented |
| Frontage sampling | Typed `ResidentialGenerationProfile`, deterministic frontage sampling, Dublin/Tralee reference anchors, and a 1,000-sample validation sweep. | Partially implemented |
| Site context | One road, one footpath, boundaries, gate, vehicle box, tree boxes, rear objects, two neighbour shells, and one utility pole. | Prototype only |
| Terrain materialization | A deterministic integer height field is passed to `gs.morphs.Terrain`. | Prototype only |
| Interaction roles | Objects declare dynamic/static/visual roles; visual objects are materialized with a Genesis kinematic material and collision disabled. | Partially implemented |
| Genesis boundary | Genesis imports remain inside the adapter; a generated scene builds and steps headlessly. | Implemented for current primitives |
| Review evidence | CLI writes a manifest, validation report, coverage CSV, and one Genesis perspective render. | Prototype only |
| Automated tests | Determinism, selected house geometry, a few connections, visual-role rejection, Genesis build/step, CLI output, and panorama compositing are covered. | Implemented for current prototype |

## Measured Current Shape

The inventory below is evidence about generated output, not profile names:

- 44 named profiles and 176 inspected profile/seed combinations.
- 72 to 107 objects per scene.
- Exactly one approach pose, two no-go regions, one lot shape, and one stay-region
  shape in every inspected scene.
- 36 distinct ordered semantic-ID topologies and 106 distinct geometry
  signatures across the 176 scenes.
- 12 distinct terrain manifests; profiles sharing a terrain difficulty often
  share the same terrain for a seed.
- Eight or nine visual-only entities per scene.
- Frontage sampling now emits additional kinds including lawns, compact-gravel
  regions, fences, hedges, railings, shrubs, planters, bicycles, bins, overhead
  wires, canopies, and water exclusions. It still does not emit soil-bed or
  patio regions from the declared kinds, or the required open-ended garden tree.
- Generated material labels now include grass and compact gravel. They still do
  not include dirt, soil, loose gravel, mud-risk, decking, or several other
  required ground classes.

These measurements are a regression baseline only. They are not diversity
targets to preserve.

## Shortcomings And Required Closure

### 1. Profile Names And Coverage Tags Are Not Evidence

Most profiles select difficulty values and house options while the same lot,
road, boundaries, vehicle, tree, rear structures, neighbourhood, task pose, and
site regions are emitted for every scene. The coverage CSV copies declared tags
without inspecting generated output. A tag such as `split-level`, `gravel`,
`topiary`, `toys`, or `shared-lane` can therefore pass coverage without the
corresponding geometry or semantics existing.

Required acceptance:

- Coverage is computed from the compiled scene and task oracle, not copied from
  requested profile tags.
- Every required tag has a typed predicate over geometry, relationships,
  materials, task state, or a reviewed visual asset. The report records the
  predicate, matching semantic IDs, and fixed seeds.
- A requested tag whose predicate is false fails generation or coverage with a
  stable reason; it is never silently retained as evidence.
- Tests deliberately remove or misconfigure one required feature and prove the
  associated coverage item fails.

### 2. No Business-Meaningful Generated Job Contract

The generator emits one hard-coded approach pose and boolean `reachable` fields,
but no route, base-pose, stabilizer, terrain-support, mast-clearance, pane-work,
water-supply, hose, expected-skip, or completion oracle demonstrates why a pane
is reachable. The safe completion pose is not validated as reachable or safe.
Consequently the scene cannot yet support the paper's job-completion, unfinished
window, fall/property-damage, terrain-adaptability, latency, water, or job-time
metrics.

Required acceptance:

- Every accepted scene includes a typed task oracle naming the start pose,
  target windows and panes, allowable work region, route candidates, approach
  poses, cleaning-base candidates, expected reachability or skip outcome,
  protected objects, water mode, hose/tank constraints, and safe completion
  pose.
- Reachability is derived from connected access, collision clearance, terrain
  support, stabilizer placement, mast workspace, and pane geometry. It is not a
  manually assigned boolean.
- Every nominal business-job scene contains at least two target windows and at
  least four cleanable panes. It provides a collision-free in-region route from
  start to at least two authorized cleaning-base/approach poses and then to the
  safe completion pose. A single-storey property may use one elevation; a
  multi-storey property must exercise targets at more than one height band.
- Exception scenes may intentionally have no valid pose for a declared target,
  but must provide a stable, mechanically explainable skip/manual-review reason
  and preserve either a safe retreat or an explicit no-turnaround recovery
  contract.
- The task oracle supplies unambiguous denominators for eligible panes,
  required panes, expected manual panes, geometric coverage, and job completion.
  Generated impossibilities must not make policy completion appear better or
  worse through denominator ambiguity.
- The M8 qualification command validates task coherence without running learned
  perception. M10 later runs the same task specs through the complete policy.

### 3. Residential Composition Is Still A Flat Hand-Written Object List

The current generator and house builder directly emit `SceneObject` boxes.
There is no house ownership compiler, window member graph, garden region tree,
imported-asset leaf contract, shared transform model, or central spatial index
as required by Decision 0004. Bounds and overlap behavior live on geometry
classes, and overlap ignores orientation and vertical separation.

Required acceptance:

- House, bounded window graph, and site/garden region-tree inputs validate before
  compiling to the immutable flat scene.
- Single-parent ownership is acyclic; attachment anchors and region connections
  resolve; foundation, threshold, step, path, and terrain interfaces agree
  within declared tolerances.
- One central geometry service derives world bounds, occupancy, broad-phase
  candidates, and spatial-index entries for every supported primitive and
  imported mesh. No semantic kind implements those operations.
- Rotation, elevation, containment, support, and clearance participate in
  validation. A two-dimensional axis-aligned overlap test cannot be the final
  collision or support oracle.
- Property tests generate valid and invalid aggregate trees and prove stable
  structured outcomes.

### 4. Window Generation Is A Small Rectangular Opening Set

Current panes are rectangular boxes with fixed front-facade arrangements. Pane
ownership points directly to `house.main`; there is no pane-local polygon,
transform, normal, approach vector, frame/member graph, opening state,
decorative-strip physical class, cleanable-island calculation, or unsupported
shape outcome.

Required acceptance:

- Complete every invariant and evidence item in the window configuration
  requirements; coverage cannot be satisfied by a whole-window template count.
- Every cleanable pane has exact pane-local 2D geometry, stable site transform,
  outward normal, approach vector, facade/window ownership, exterior
  obstruction geometry, and cleanability outcome.
- Supported shape, subdivision, operating-style, reveal/projection, glazing,
  state, elevation, obstruction, and cleanability axes achieve complete
  pairwise coverage across compatible declared values in the checked-in neutral
  evaluation matrix. Incompatible pairs are explicit capability-manifest
  exclusions, not absent tests.
- Exterior decorative strips and true divided members alter collision and
  cleanable regions after cleaning-head clearance expansion; between-glass and
  printed grids alter only visual/perception evidence.
- Non-rectangular, multi-plane, open, obstructed, and residual-too-narrow cases
  produce executable clean or structured skip/manual-review outcomes.

### 5. Garden, Front-Yard, Side-Access, And Backyard Diversity Is Mostly Absent

The current lot is fixed and does not contain a region tree. Rear objects are
present in nearly every profile, but that is not varied backyard topology.
There is no generated lawn region despite lawn being a headline requirement.

Required acceptance:

- Front, side, and rear outdoor spaces compile from rooted region trees with
  variable counts, polygon shapes, adjacency, containment, elevation bands,
  materials, access connections, structures, vegetation, and contents.
- A generated/property-test suite of at least 100 seeds per declared settlement
  family demonstrates more than one value for each supported independent axis
  and complete pairwise coverage for compatible region type, material,
  elevation, connection, and content categories.
- Fixed Dublin, Tralee, and backyard scenes satisfy their per-image or declared
  checklists through derived predicates and review artifacts.
- Access gates and paths connect to purposeful destinations. Required access is
  not blocked accidentally; intentional blockage carries an expected exception
  and recovery outcome.
- Rear-garden completion satisfies the backyard completion rule, including
  approach and retreat behavior, rather than presence of rear-labelled boxes.

### 6. Asset Leaves Are Primitive Placeholders, Not An Import Pipeline

The vehicle and clutter are boxes. There are no source manifests, licenses,
normalization, decimation, LODs, derived hashes, centrally fitted bounds, or
generic conservative collision proxies.

Required acceptance:

- The representative car, shovel, tyre, bench, bin, tool, toy, and garden-
  furniture fixtures all pass through one data-driven import pipeline.
- Re-importing unchanged source data produces identical derived hashes and
  normalized transforms.
- Render-mesh and collision-proxy complexity budgets are explicit and enforced.
  Reachable/protected assets have conservative proxies; provably unreachable
  context has no collision/contact state.
- Adding a fixture asset requires catalog data and source files only, with no
  semantic-kind-specific bounds, proxy, Genesis, or renderer branch.

### 7. Terrain Is Materialized By Genesis But Authored By A Custom Sine Function

The adapter correctly passes a height field to Genesis, but the generator
hand-builds a single 0.5 m grid with sinusoidal nonnegative relief and hard-coded
flat rectangles. It has no surface ownership, normal, slope, cross-slope,
roughness, confidence, traversability, stabilizer suitability, support query,
structural terrain join, or Genesis/contact comparison.

Required acceptance:

- Residential terrain profiles use the version-pinned Genesis terrain families
  and parameters through a simulator-neutral request/realization boundary; the
  repository does not maintain a competing lawn relief algorithm.
- Deterministic queries expose height, normal, slope/cross-slope, roughness,
  material ownership, confidence, drive suitability, and stabilizer suitability
  at wheel/foot scale.
- Fixed terrain cases cover all required hard, loose, soft-risk, transition,
  slope, root/rut/depression, camber, and explicit step/kerb/retaining features.
- Neutral queries and Genesis materialized contact/height evidence agree within
  checked-in tolerances. Unsupported resolution/topology fails rather than
  flattening or forming a false ramp.
- Terrain-driven route and cleaning-base decisions feed the task oracle and
  stability evidence.

### 8. Rendering Is Debug Visualization

The current Genesis view uses primitive meshes, kind-based flat colours, and a
post-composited sky. There are no visual contracts, licensed assets, UVs,
textures, realistic glass, LOD/HLOD rules, lighting profiles, diagnostic passes,
or performance manifests.

Required acceptance:

- Complete the realistic rendering pipeline checklist for `ci_fast`, `review`,
  and `perception_eval` profiles.
- Each profile has checked-in numeric entity, triangle, texture-memory, peak-
  memory, build, step, and render budgets measured on a named reference runner.
  CI compares to those values and fails instead of silently reducing fidelity.
- Review evidence covers overview, facade-normal, oblique, robot, cleaning-head,
  side-access, and backyard cameras plus required diagnostic views.
- Human review uses a checklist and records disposition for visible floating,
  intersection, scale, surface, glass, repetition, LOD, and lighting defects.

### 9. Visual-Only Context Has No Complete Promotion Or Cost Proof

The validator rejects a visual object inside one hard-coded rectangular task
envelope, but it does not compute the union of drive, stabilizer, mast, tool,
hose, fault, recovery, or manual-transit envelopes. The report's promotion field
is unused, and no all-rigid versus tiered benchmark exists.

Required acceptance:

- Envelope membership derives from the task oracle and robot geometry, including
  every required normal and recovery motion.
- A context object inside any envelope is deterministically rejected or promoted
  to collidable with a stable reason and recorded semantic ID.
- Visual-only objects produce render/semantic evidence but zero rigid collision,
  contact, or constraint state in Genesis.
- The fixed all-rigid versus tiered benchmark records counts, memory, build,
  reset, step, and render costs and preserves identical task collision and policy
  outcomes.

### 10. Validation And Failure Coverage Are Too Narrow

The current validator checks missing parents, a fixed pane-parent string, one
visual envelope, presence of an approach pose, and presence of one reachable and
one unreachable pane. It does not validate most rejection reasons promised by
M8, and `ResidentialSceneSpec` itself rejects duplicate IDs before the validator
can report its duplicate-ID reason.

Required acceptance:

- Schema and validator ownership are arranged so every promised generation or
  validation failure is observable through a stable structured code.
- Tests cover duplicate/missing references, cycles, invalid anchors, invalid or
  self-intersecting polygons, lot/context escape, unsupported/floating objects,
  unintended intersections, clearance failures, incoherent terrain joins,
  invalid window graphs, unreachable required access, unsafe completion/retreat,
  false coverage declarations, and visual-role violations.
- Validation reports include offending semantic IDs, relevant geometry or
  relationship IDs, profile/seed/revisions, and enough numeric evidence to
  reproduce the decision.
- No invalid partial scene reaches Genesis or policy.

### 11. Occupied Sites Need Deterministic Change Cases

The paper correctly notes that cars, doors, gates, vegetation, and ordinary
objects can change. Current M8 output is static, so policies cannot be evaluated
for replanning when a valid route or target becomes obstructed.

Required acceptance:

- The neutral scenario contract can declare fixed-seed, simulation-time events
  affecting supported movable or stateful objects without using wall-clock time.
- Fixed cases cover a gate/door state change, a vehicle or bin blocking a prior
  route/base pose, and vegetation or clutter changing visibility/clearance.
- Every change invalidates affected cached route, reachability, or perception
  evidence and produces a deterministic replan, skip, stop, or intervention
  expectation while preserving the semantic site boundary.

## Business Acceptance Model

M8 is an environment qualification milestone, not a claim that the complete
robot policy succeeds. It is accepted only when it provides the following
measurable substrate for the paper and PRD outcomes:

| Business question | Required M8 evidence | Consumed later by |
| --- | --- | --- |
| Can the robot complete useful portions of ordinary jobs? | Task oracle with eligible/required/manual pane denominators, multiple targets, justified reachability, valid routes/base poses, and expected exceptions. | M10 job completion percentage and unfinished-window metrics |
| Can it avoid harming people, property, glass, and itself? | Protected objects, collision geometry, no-go/stay regions, terrain/support truth, clearance envelopes, and deterministic hazard cases. | M7/M10 boundary, collision, fall, and property-contact outcomes |
| Can it work across realistic terrain and access? | Stratified hard/loose/soft-risk surfaces, slopes, steps, narrow access, support queries, and scenario difficulty evidence. | M4/M7/M10 terrain adaptability and stability authorization |
| Can a cleaner reach front, side, and rear work without excessive manual repositioning? | Connected site topology, side/back access, retreat rules, hose/tank mode, task sequence, and travel distances. | M10 intervention count, autonomous travel share, and job time |
| Is simulation fast enough for policy development? | Concrete versioned generation/build/step/render/memory budgets and benchmark reports. | Training/evaluation throughput and latency reporting |
| Will visual models see occupied residential scenes rather than debug blocks? | Licensed low-resolution assets, realistic surfaces/glass/lighting, viewpoint coverage, diagnostic outputs, and review dispositions. | M9 perception proposal evaluation |
| Are results repeatable and explainable? | Fixed seeds/revisions, derived coverage, stable IDs/reasons, task oracle, and replayable state changes. | Regression, support, and research reporting |

### Qualification Suites

M8 completion requires four separately reported suites:

1. **Neutral property suite:** at least 100 seeds per declared settlement family.
   It runs generation, regeneration, composition, coverage-predicate, task-oracle,
   and invalid-mutation tests without Genesis. Every accepted output validates;
   every repeated output is identical; expected-invalid mutations fail with the
   specified reason.
2. **Reference closure suite:** fixed Dublin, Tralee, and owner-declared backyard
   scenes. Every checklist item links to a capability ID, derived predicate,
   semantic IDs, deterministic test, and review artifact or an explicitly
   approved deferral. A declared tag alone cannot close an item.
3. **Genesis qualification suite:** the smallest fixed set that covers every
   geometry primitive, interaction role, terrain family, renderer profile, and
   state-change mechanism. Every scene resets, steps, renders, preserves IDs,
   and meets its checked-in numeric budget on the named runner.
4. **Business-job handoff suite:** at least 12 fixed scenes spanning terrace,
   semi-detached, detached, bungalow, front-only, side/rear access, narrow gate,
   split level, soft-risk ground, vehicle occlusion, dense clutter, and one
   dynamically blocked case. M8 proves each task oracle is coherent; M10 must
   publish policy results over the same immutable suite.

### Required Machine-Readable Outputs

One qualification command must emit and fail on the following artifacts:

- generator, asset, capability, terrain, visual, renderer, and benchmark
  manifests with revisions;
- per-scene compiled manifest, validation report, derived coverage evidence,
  task oracle, expected outcomes, and deterministic digest;
- suite-level coverage matrix, compatible pairwise-coverage report, failure-
  reason coverage, scene-cost report, and business-job inventory;
- Genesis materialization/contact/interaction-role evidence and rendering
  contact sheets; and
- a summary that distinguishes passed, failed, unsupported, and approved-
  deferred requirements. Unsupported or deferred work cannot be counted as
  passed coverage.

## Completion Decision

The current implementation passes only the foundational subset described
above. M8 becomes complete only when all non-deferred requirements in this
audit, the milestone gate, the task specification, and the linked specialist
checklists have machine-readable evidence. A successful render, a list of
profile names, or green prototype tests is insufficient.
