# Software Implementation Plan

Status: Proposed
Priority: P0 robotics-policy validation
Owner: Maksym Riabov
Related documents:

- [Product requirements](../product/prd.md)
- [Robot runtime architecture](./robot-runtime/architecture.md)
- [AI/ML architecture](./ai-ml/architecture.md)
- [Simulation architecture](./simulation/architecture.md)
- [MVP software stack](./stack.md)
- [Software quality standards](./quality-standards.md)

## 1. Purpose

This document turns the product and architecture decisions into a tactical implementation sequence. It defines the first executable capability, feature dependencies, pull-request-sized milestones, acceptance gates, and deferred work for the P0 software-only robotics-policy milestone.

The P0 outcome is a representative end-to-end autonomous job in Genesis, completed under human supervision without routine human driving, target selection, alignment confirmation, or per-pane completion confirmation. P0 validates policy, runtime, deterministic safety and stability, simulation integration, and business-relevant job execution. It does not claim physical readiness or real-world cleaning quality.

## 2. Delivery Principles

1. Deliver working capabilities. Each milestone should leave an executable behavior or measurable acceptance result, not only disconnected infrastructure.
2. Keep policy independent from Genesis. Policy and runtime code depend on typed simulator-neutral contracts; fake and Genesis environments implement those contracts.
3. Establish deterministic authority before learned behavior. AI/ML proposes targets or actions, while runtime safety gates authorize bounded commands.
4. Use oracle-backed inputs before model-backed inputs. First prove mission behavior using exact simulated geometry, then replace oracle providers through the same contracts.
5. Fail closed on stale, uncertain, or missing safety inputs.
6. Use simulation time inside policy and scenario code. Wall-clock time must not determine reproducible simulation behavior.
7. Record structured events from the first executable capability so failures can be replayed and evaluated.
8. Keep productionization out of P0. Physical firmware, Raspberry Pi packaging, operator applications, platform services, and sim-to-real validation remain P2.

## 3. Intended Dependency Direction

```mermaid
flowchart LR
    Scenario["Scenario / mission input"] --> Policy["Policy and job workflow"]
    Policy --> Runtime["Runtime controller"]
    Runtime --> Safety["Deterministic safety gates"]
    Safety --> Command["Validated semantic command"]
    Command --> Environment["Fake or Genesis environment"]
    Environment --> Observation["Typed observation, result, or fault"]
    Observation --> Runtime
    Runtime --> Events["Structured event log"]
    Model["Oracle, replay, or model provider"] --> Policy
```

The policy runner must not import Genesis APIs. Genesis owns reset, stepping, and simulation time. The runtime exchanges typed observations, proposals, validated commands, command results, and faults with any environment adapter.

## 4. Proposed Package Shape

The initial package should use a `src` layout. Names may change as implementation exposes better boundaries, but dependency direction should remain stable.

```text
src/robot_cleaner/
├── cli.py
├── config.py
├── domain/
│   ├── commands.py
│   ├── events.py
│   ├── faults.py
│   ├── job.py
│   ├── observations.py
│   ├── proposals.py
│   ├── results.py
│   └── state.py
├── runtime/
│   ├── controller.py
│   ├── safety.py
│   ├── state_machine.py
│   └── stability.py
├── policy/
│   ├── alignment.py
│   ├── cleaning.py
│   ├── mission.py
│   ├── navigation.py
│   └── sequencing.py
├── simulation/
│   ├── clock.py
│   ├── environment.py
│   ├── fake.py
│   ├── genesis/
│   │   ├── environment.py
│   │   ├── rendering.py
│   │   └── assets/
│   └── scenarios/
├── models/
│   ├── oracle.py
│   ├── protocol.py
│   └── replay.py
└── telemetry/
    ├── artifacts.py
    └── logger.py
```

Do not create every module in the first pull request. Add modules when their owning delivery milestone begins.

## 5. Delivery Roadmap

### Milestone 1: Robot Runtime And Command Lifecycle

Branch slug: `feature/p0-robot-runtime`

Goal: establish the smallest complete command path from runtime state through deterministic authorization to a simulated result.

Implement:

- Typed workflow states: `BOOTING`, `DISABLED`, `MANUAL`, `ASSISTED`, `READY_TO_CLEAN`, `CLEANING`, `PAUSED`, `FAULT`, and `E_STOP`.
- Typed physical modes: `TRANSPORT`, `MOBILITY`, `STABILIZING`, `MAST_OPERATION`, `CONTROLLED_RECOVERY`, and `FAULT_LOCKOUT`.
- Bounded semantic command, observation, result, and fault contracts.
- Sequence ID, simulation timestamp, and command freshness semantics.
- A simulator-neutral environment protocol and deterministic fake environment.
- A fake simulation clock.
- Structured state-transition, command-accepted, command-rejected, and command-result events.
- A CLI demonstration that boots, enables mobility, executes a bounded drive command, stops, and writes events.

Acceptance gate:

- `BOOTING -> DISABLED -> MANUAL` and entry into `MOBILITY` work through explicit valid transitions.
- A bounded drive command reaches the fake environment only after authorization.
- The same command is rejected in `MAST_OPERATION`, `FAULT_LOCKOUT`, and `E_STOP` with stable reason codes.
- A stale command is rejected.
- A fixed input and seed produce the same ordered event stream.
- Formatting, linting, strict typing, file-size, and tests pass in CI and locally.

### Milestone 2: Safety Enforcement And Operator Control

Branch slug: `feature/p0-safety-authority`

Goal: make deterministic runtime authority explicit before adding autonomous behavior.

Implement:

- Drive/mast mutual exclusion.
- Mast/head mobility-safe and stabilizer-retracted drive preconditions.
- Stationary chassis, drive-hold, deployed stabilizers, and support-load mast preconditions.
- Pause, resume, abort, E-stop, and fault-reset behavior.
- Local, remote, and autonomy authority ordering.
- Command watchdog and stale-observation behavior.
- Operator intervention events without building a UI.

Acceptance gate:

- Invalid cross-mode commands cannot reach an environment adapter.
- E-stop preempts every workflow state and disables drive, mast, and water commands.
- Resume requires an explicit authorized transition.
- Loss of required freshness or keepalive produces the defined safe outcome.
- Stateful property tests exercise command/state/mode sequences and preserve safety invariants.

### Milestone 3: Robot Simulation Foundation

Branch slug: `feature/p0-robot-simulation`

Goal: prove the selected Genesis version and model format can implement the runtime contracts before detailed scenario work.

Implement:

- Pin Genesis and any required runtime dependencies.
- A minimal primitive model containing chassis motion, representative mast joints, cleaning-head frame, and two stabilizer contacts.
- Genesis environment reset, step, observation, command-result, and fault mapping.
- Stable semantic actuator and sensor identifiers.
- Fixed-seed scenario replay.
- A short architecture decision recording the initial URDF/Xacro or MJCF choice and observed Genesis limitations.

Acceptance gate:

- The runtime-kernel demonstration runs against Genesis without policy code importing Genesis.
- A fixed-seed smoke scenario is repeatable within documented tolerances.
- Joint limits, contact state, simulation time, reset behavior, and command failures map into typed runtime results.
- CI has a documented strategy for Genesis tests, including any GPU or headless constraints.

### Milestone 4: Stability And Wind Safety

Branch slug: `feature/p0-stability-policy`

Goal: create an interpretable stability gate using versioned estimated parameters and explicit uncertainty.

Implement:

- Versioned mass, center-of-mass, geometry, support, mast, tank, slope, contact, and wind parameters.
- Support-polygon and center-of-mass calculations.
- Overturning moment and stability margin calculation.
- Safe-now, safe-to-move, safe-to-clean, maximum-extension, maximum-yaw, maximum-elevation, and reason outputs.
- Input freshness and uncertainty handling.
- Initial `1.5 kg`, `5 kg`, and `8 kg` mast cases.
- Mean, ramp, step, repeated, and direction-reversal lateral gust inputs.

Acceptance gate:

- Known hand-calculated fixtures match the implementation within stated numerical tolerances.
- Insufficient stabilizer load, stale wind/load state, unsafe slope, and negative margin fail closed.
- Increasing an adverse force cannot improve stability margin for an otherwise fixed pose.
- Generated tests cover mast extension, yaw, elevation, tank fill, slope, stabilizer geometry, and wind ranges.

### Milestone 5: Autonomous Pane Cleaning

Branch slug: `feature/p0-single-pane-cleaning`

Goal: autonomously clean one rectangular pane using exact simulator geometry and deterministic policy.

Implement:

- Oracle pane and cleaning-start-pose provider.
- Stabilize, authorize mast operation, align, enable water, execute coverage, disable water, and retract workflow.
- Vertical cleaning passes with configurable overlap.
- Optional edge or rinse pass represented as a path, without detailed dirt or water physics.
- Pause, resume, abort, contact-loss, over-threshold force-transient, low-water,
  and actuator-limit handling.
- Geometric path-coverage calculation and pass result.

Acceptance gate:

- One rectangular pane completes without routine human confirmation.
- Water is enabled only during allowed cleaning states.
- Coverage meets the configured threshold without leaving pane or safety limits.
- Injected contact, water, actuator, pause, and E-stop faults produce the specified safe outcomes and event log.

Integration dependency: M5's policy must consume M4's authoritative
versioned safety-gate contract for `safe_to_clean`, limits, freshness,
uncertainty, and stable reason codes. A deterministic fake may support early
M5 unit and fake-environment work, but M5 must not duplicate stability logic
and cannot claim its final Genesis acceptance gate until it replaces that fake
with M4's implementation.

### Milestone 6: Multi-Window Job Execution

Branch slug: `feature/p0-job-workflow`

Goal: turn a successful pane pass into a multi-window autonomous job.

Implement:

- Job, window, and pane entities with stable identifiers.
- Reachability, priority, estimated execution cost, and status fields.
- Deterministic initial sequencing based on reachability, travel cost, and mast repositioning cost.
- Pane and window states: pending, in progress, complete, second pass, skipped, manual-cleaned, and failed.
- Continue-after-skip behavior.
- Append-only structured job events and a machine-readable job summary artifact.

Acceptance gate:

- A multi-pane job sequences and completes reachable panes.
- An unsafe or unreachable pane is skipped without resetting the job.
- Replaying the same event stream reconstructs the same job state.
- The summary records completed, skipped, failed, second-pass, intervention, runtime, water, and battery estimates.

### Milestone 7: Site-Bounded Autonomous Navigation

Branch slug: `feature/p0-site-navigation`

Goal: autonomously move between windows while enforcing the semantic operating region.

Implement:

- Structured `stay_region`, `no_go_region`, semantic confidence, localization confidence, freshness, and boundary-buffer contracts.
- Oracle-backed site geometry before semantic reconstruction.
- Deterministic trajectory validation against site and obstacle geometry.
- Conservative navigation between window approach poses.
- Stop-before-boundary behavior under localization or boundary uncertainty.
- Safe in-region job-completion pose.

Acceptance gate:

- The robot visits at least two window approach poses and completes their panes.
- Autonomous and remote-assisted commands cannot cross `no_go_region` or leave `stay_region`.
- Degraded confidence or stale localization stops motion inside the configured buffer.
- Completion, fault, recovery, and connectivity-loss scenarios never trigger autonomous site exit.

### Milestone 8: Procedural Residential Environment Generation

Branch slug: `feature/p0-procedural-environments`

Goal: generate diverse, reproducible residential Genesis sites that resemble
real operating environments rather than clean, flat, empty concrete test pads.

Implement:

- A simulator-neutral, versioned scene specification and generator manifest
  containing the seed, generator revision, asset-catalog revision, dimensions,
  semantic labels, ground-truth geometry, and generation decisions.
- A compositional residential-property grammar covering detached,
  semi-detached, and terraced arrangements where practical, including house
  fronts/facades, multiple elevations, doors, windows and panes, side
  entrances/passages, rear extensions, and neighbouring or rear houses.
- The aggregate composition model from [Decision
  0004](../decisions/0004-aggregate-scene-composition.md): houses own structural
  child trees, windows own bounded internal graphs, gardens/front yards own
  rooted region trees with derived spatial relationships, and cars or similar
  reusable objects are imported asset leaves. All compile to a small shared
  geometry vocabulary with centrally derived bounds; semantic component kinds
  do not implement bounding boxes, public CSG, equivalent BReps, or generic
  Genesis materialization logic.
- A single imported-asset pipeline for cars and ordinary clutter—including
  shovels, tyres, benches, bins, tools, toys, and garden furniture—that
  normalizes and decimates render meshes, records provenance and derived hashes,
  derives bounds centrally, and generates or selects optional coarse
  conservative collision proxies from a small shared primitive/convex
  vocabulary. Precise per-triangle collision and per-asset proxy code are not
  M8 requirements. Genesis never loads the high-detail source mesh. Reachable
  objects default to an aggressively decimated runtime mesh that both renders
  and collides so failed avoidance produces real contact; a separate proxy is an
  optional measured-cost fallback. Provably unreachable visual-only context has
  no collision at all.
- The CC0 acquisition and pinned distribution boundary from [Decision
  0005](../decisions/0005-m8-cc0-asset-sourcing-and-distribution.md): selective
  Poly Haven/ambientCG and verified gap sourcing for the non-commercial PoC,
  deterministic low-resolution GLB/texture preparation, and a small
  project-owned Hugging Face dataset locked to an immutable revision and hashes.
- An open-ended window-assembly grammar rather than a finite template enum. It
  composes opening shape, frame/pane topology, mullions/transoms/bars,
  operating style, projection/reveal, glazing treatment, state, elevation,
  obstruction, cleanability, and multi-plane transforms. The detailed minimum
  is the [procedural window configuration
  checklist](../research/procedural-environments/window-configuration-requirements.md).
- Decorative strip generation distinguishes true divided lights, projecting
  exterior applied/bonded strips, removable strips, between-glass strips, and
  printed/visual grids. Exterior strips contribute collision geometry and
  split cleanable coverage after cleaning-head clearance dilation; internal or
  visual strips affect perception evidence without inventing an obstruction.
- Dublin reference-backed frontage variation including zero/shallow setbacks,
  raised ground floors, lower-ground/basement windows, entrance stairs and
  landings, projecting bays/porches, facade-side access, shared or ambiguous
  drives, high and low walls, railings, gates, and hedge-enclosed frontages.
- Tralee reference-backed variation including detached and semi-detached lots,
  bungalows, deeper setbacks, single/dual side drives, curved and decorative
  boundaries, picket fences, conservatory/glazed extensions, topiary and mature
  tree enclosure, multiple on-lot vehicles, and overhead utilities.
- Bounded neighbourhood generation around the active property, including
  adjacent lots and houses, street segments, footpaths, verges, kerbs,
  driveways, parked vehicles, walls/fences, utility poles, streetlights, signs,
  and other context needed to make site boundaries and occlusion realistic.
- Property and access geometry including front gardens, lawns, driveways,
  paths, walls, fences, gates, steps, stairs, kerbs, level changes, slopes,
  cross-slopes, and irregular ground.
- An expressive garden/site layout grammar based on parameterized regions and
  relationships rather than a fixed list of whole-garden templates. It must
  support variable counts, shapes, extents, orientations, adjacency, nesting,
  connectivity, elevation, materials, contents, and front/side/rear placement.
- Ordinary garden structures and arrangements including patios, decks, sheds,
  greenhouses, conservatories, pergolas, raised beds, retaining walls, ponds or
  other water-feature exclusions, hedges, clotheslines, compost/storage areas,
  and subdivided or multi-level garden zones where selected by the scene
  profile.
- Owner-declared backyard/rear-garden coverage including side/rear entry,
  irregular and split-level topology, mixed wet/soft/hard ground, rear facade
  and extension glazing, outbuildings, trees/overhead obstacles,
  utility/storage zones, dense transient clutter, and explicit retreat or
  no-turnaround behavior. The detailed minimum is the
  [backyard requirements checklist](../research/procedural-environments/backyard-requirements.md).
- Trees and other vegetation represented with semantic trunks, canopy or branch
  clearance, ground occupancy, occlusion, and mast/navigation exclusion where
  relevant; tree roots may contribute configured local ground irregularity.
- Surface variation including natural and manufactured stone, paving,
  concrete, tarmac, compact and loose gravel, dirt, mud-risk semantics, grass,
  and planted/soil areas, with configurable wet or low-traction semantics
  without claiming production-grade soil or fluid physics.
- A Genesis-backed terrain pipeline configured through simulator-neutral
  residential profiles rather than a hand-built lawn height-field generator.
  The adapter uses version-pinned `gs.morphs.Terrain` families/parameters and
  exports deterministic materialized queries for height, normal,
  slope/cross-slope, roughness, surface ownership, and support suitability. It
  covers bounded lawn/grass relief, roots, ruts, depressions, gravel/dirt
  irregularity, driveway grade/camber, mixed transitions, and explicit
  non-heightfield structures. The detailed minimum is the [M8 terrain and ground-stability
  checklist](../research/procedural-environments/terrain-and-stability-requirements.md).
- A Genesis beyond-rigid-ground comparison, not a hand-built soft-ground solver.
  Fixed equivalent terrain cases determine whether a supported localized
  MPM/FEM/PBD body composition changes wheel/stabilizer support, chassis attitude,
  or stability authorization relative to rigid `Terrain`, while recording
  geometry/material compatibility, coupling, timestep/substeps, solver-domain
  and particle/grid resolution, determinism, memory, and build/step cost. The
  rigid Genesis terrain profile remains the required fallback.
- A realistic but performance-bounded rendering pipeline with low-resolution
  task-recognizable render meshes, asset-specific LOD/HLOD rules, UVs, a
  versioned residential surface/texture catalog, glass and reflective
  appearance, seeded weathering and lighting variation, and distinct fast-CI,
  review, and perception-evaluation profiles. The detailed minimum is the [M8
  realistic rendering pipeline
  checklist](../research/procedural-environments/realistic-rendering-pipeline-requirements.md).
- Nearby vehicles and structured clutter such as bins, plant pots, garden
  furniture, hoses, cables, drains, downpipes, lights, debris, tools, toys,
  storage items, and other residential obstacles selected from a versioned
  catalog.
- Stable semantic identities and geometry for buildings, facade elements,
  panes, approach poses, traversable surfaces, stay/no-go regions, steps,
  drops, obstacles, protected objects, stabilizer exclusions, and clutter.
- Constraint-aware placement so generated assets do not silently intersect,
  float, block every route, invalidate required doors/windows, or create
  physically incoherent property layouts.
- Generation controls for density, terrain difficulty, access width,
  occlusion, clutter, parked-car proximity, reachable/unreachable panes, and
  nominal versus exception scenarios.
- A Genesis materialization boundary that consumes the neutral scene
  specification; policy, job, navigation, and generation logic must not import
  Genesis APIs.
- Explicit `DYNAMIC_RIGID`, `STATIC_COLLIDABLE`, and `KINEMATIC_VISUAL`
  interaction roles plus a conservative 3D task interaction region containing
  all normal, fault, recovery, manual-transit, drive, stabilizer, mast/tool/hose,
  contact, support, collision-test, and sensor-physics envelopes. Every object
  entirely outside that region materializes as visual-only Genesis kinematic
  context with no physics state; touching/inside objects remain collidable or
  dynamic. External context may use deterministic simulation-time visual motion
  only while its full trajectory stays outside the region. The verified contract
  and promotion rules are defined in [Genesis visual-only context
  research](../research/procedural-environments/genesis-visual-only-context.md).
- Fixed regression seeds, a broader deterministic evaluation seed set, scene
  manifests, validation reports, and rendered review sheets. The initial
  coverage basis includes the decomposed [Dublin residential frontage
  references](../research/procedural-environments/dublin-residential-frontages/README.md)
  and [Tralee residential frontage
  references](../research/procedural-environments/tralee-residential-frontages/README.md).

Acceptance gate:

- The [M8 implementation tracker](../development/tasks/m8-implementation-tracker.md)
  is the code audit and gap-closure execution ledger. M8 cannot be marked complete
  while an undeferred required item lacks the named capability, derived
  evidence, deterministic test, and review or benchmark artifact.
- Product requirements `ENV-001` through `ENV-010` pass. In particular, nominal
  business-job scenes contain multiple target windows/panes, justified routes
  and base poses, safe completion, and unambiguous completion denominators;
  exception scenes have evidence-backed outcomes and safe retreat or explicit
  recovery behavior.
- Every distinct generated model/assembly family and imported LOD/proxy has a
  current digest-bound visual-inspection record covering canonical model views,
  geometry/collision/task overlays, and resolved defects. Final reference and
  business scenes have the required independent second review.
- Regenerating a scene with the same seed and versioned inputs produces the
  same ordered manifest, stable semantic identifiers, and geometry within
  documented numerical tolerances.
- A checked-in fixed-seed suite collectively demonstrates every required scene
  family: house fronts, front gardens and lawns, mature trees and other
  vegetation, nearby cars, surrounding buildings and neighbourhood context,
  walls, side entrances, rear extensions, rear or neighbouring houses, doors,
  windows/panes, clutter, stone/concrete/dirt and other mixed ground materials,
  elevation changes, irregular ground, steps/stairs, and garden surroundings.
- Fixed profiles derived from the Dublin references cover a raised-basement
  terrace, zero-setback bay-window frontage, occupied shallow drive, high-wall
  narrow-gate site, dense-hedge frontage, and mixed lawn/driveway terrace row.
- Fixed profiles derived from the Tralee references cover a mature-tree gravel
  lot, adjacent occupied drives, wide gated semi-detached drives, car-occluded
  hardstanding, multi-glazed bungalow, hedge-partitioned bungalow, and
  topiary-dense pedestrian-gate site.
- Fixed backyard profiles cover narrow side access with reverse-only retreat,
  split levels, rear extension/conservatory geometry, family clutter,
  utility/outbuilding density, mature-tree soft ground with no valid base pose,
  and shared/rear-lane boundary enforcement.
- Generated scenes contain coherent navigation and cleaning tasks, including
  reachable and unreachable panes, at least one valid window approach route,
  meaningful obstacles or exceptions, and a safe in-region completion pose.
- Representative neighbourhood seeds place the active property inside a
  coherent street and adjacent-lot context while labeling public roads,
  footpaths, neighbouring property, and non-target buildings outside the
  autonomous work region.
- Scene validation rejects intersections, unsupported/floating assets,
  invalid polygons, out-of-bounds placements, unusable required access, and
  missing semantic or ground-truth references with stable reason codes.
- Composition validation proves acyclic single-parent aggregate/region trees,
  valid bounded window relationships and named anchors, coherent
  foundation/terrain and door/step/path interfaces, geometry-derived bounds,
  and data-only import of representative vehicle/clutter assets without
  semantic-kind-specific spatial or materialization code.
- The evaluation set varies property topology, terrain, surface material,
  access width, slope/elevation, tree placement and canopy clearance,
  neighbourhood layout, vehicle placement, obstacle density, and clutter
  without relying on unseeded randomness.
- Coverage is derived from compiled geometry, relationships, materials, task
  state, and reviewed assets. Requested profile tags do not count when their
  predicates have no matching scene evidence.
- A neutral property suite runs at least 100 seeds per declared settlement
  family, and its compatible window and garden/site axes achieve complete
  pairwise coverage or record explicit capability-manifest exclusions.
- At least 12 immutable business-job handoff scenes span the required property,
  access, terrain, occlusion, clutter, and deterministic-change strata and
  expose the metric inputs required by the paper and PRD for unchanged M10 use.
- Generated-test coverage demonstrates that garden topology is not selected
  from a small finite set: region counts, adjacency graphs, shapes, materials,
  elevation bands, access connections, structures, vegetation, and clutter
  compositions vary independently within declared compatibility constraints.
- Window coverage is not satisfied by ten fixed meshes. Generated/property
  tests and a coverage matrix exercise the declared shape, subdivision,
  operation, depth, glazing, state, elevation, obstruction, and cleanability
  axes, including non-rectangular and multi-plane cleaning targets.
- Look-alike decorative-grid cases prove that exterior applied strips exclude
  and segment cleaning paths while between-glass or printed grids do not.
  Narrow residual regions produce structured skip/manual-review outcomes rather
  than paths that collide with a strip.
- Genesis can reset, step, and render representative generated scenes while
  preserving stable identifiers and simulator-neutral runtime contracts.
- Fixed-seed review scenes satisfy the realistic-rendering checklist across
  foreground active-property assets and bounded neighbourhood context. Fast
  and review profiles meet versioned measured budgets for mesh/texture memory,
  entity/triangle counts, build, step, and render cost; lowering visual LOD
  cannot change task semantics, collision outcomes, or cleanability geometry.
- Terrain acceptance seeds prove stability-relevant differences from a flat
  approximation across uneven grass, roots/depressions, gravel/dirt, sloped or
  cambered hardstanding, mixed hard/soft edges, and unequal stabilizer support.
  Neutral height/normal queries agree with Genesis terrain materialization and
  contact evidence within versioned tolerances; unsupported terrain fails
  explicitly rather than flattening.
- Visual-only neighbourhood context renders and retains semantic ground truth
  while contributing no rigid collision/contact/constraint state. Any context
  object intersecting a conservative robot/task envelope is rejected or
  promoted to `STATIC_COLLIDABLE` with a stable reason.
- An all-rigid versus tiered-materialization benchmark records cold/warm build,
  first render/reset, step, render, memory, and geometry/entity counts and
  demonstrates a material cost reduction without changing task-relevant
  collision or policy outcomes.
- Review artifacts make scene diversity and coverage inspectable; passing the
  gate does not claim photorealism, real cleaning quality, or sim-to-real
  perception transfer.

Integration dependency: M8 builds on M3's Genesis boundary and M7's local site
frame, semantic-region, approach-pose, and deterministic navigation contracts.
Its semantic ground truth supports scenario validation and later model
evaluation, but it does not itself authorize motion or replace runtime safety
gates.

### Milestone 9: AI Proposal Integration

Branch slug: `feature/p0-model-integration`

Goal: replace oracle decisions incrementally without changing runtime safety authority.

Implement:

- A common provider interface for oracle, recorded/replay, stub-worker, and later GPU-backed model providers.
- Structured proposals containing model revision, source-observation timestamp, target or action, confidence, uncertainty, and debug metadata.
- Confidence, staleness, visibility, job-context, collision, boundary, and stability gates.
- Deterministic outcomes: execute, skip, stop, request intervention, or enter manual fallback.
- Evaluation records comparing provider proposals to oracle or scenario ground truth.

Acceptance gate:

- Valid proposals pass through existing deterministic gates and execute.
- Stale or low-confidence proposals cannot directly command motion.
- Model unavailability produces a safe stopped or manual-fallback workflow and records the autonomous job as incomplete.
- Switching providers requires configuration, not policy or safety rewrites.

### Milestone 10: End-To-End Autonomous Job Validation

Branch slug: `feature/p0-reference-scenario`

Goal: integrate the prior milestones into the P0 product acceptance run.

Implement:

- A procedurally generated representative residential site from M8 with multiple reachable panes, at least one obstacle or exception, non-trivial terrain and clutter, semantic site limits, and wind/load variation.
- Autonomous site inference or the selected model-backed approximation replacing the oracle boundary where feasible.
- Autonomous navigation, sequencing, stabilization, alignment, cleaning, completion handling, and safe in-region finish.
- Intervention, unsafe-proposal rejection, latency, failure, water, battery, coverage, and runtime metrics.
- Reproducible scenario manifest containing seed, software revision, Genesis version/configuration, parameter revision, and model-provider revision.
- Human-readable and machine-readable evaluation reports.

Acceptance gate:

- The representative end-to-end job completes in Genesis under supervision without routine human driving, target selection, alignment confirmation, or per-pane confirmation.
- The run satisfies the P0 acceptance criteria in the PRD, robot runtime, AI/ML, and simulation architecture documents.
- Required failures stop, skip, request intervention, or enter fallback without violating deterministic safety constraints.
- Repeated seeded runs meet documented success and safety thresholds.

## 6. Feature Tactics

### 6.1 Navigation And Semantic Boundary

Implement boundary enforcement separately from boundary inference:

1. Supply exact `stay_region` and `no_go_region` geometry from the scenario.
2. Prove deterministic path rejection, stop buffers, and uncertainty behavior.
3. Introduce a semantic reconstruction provider through the same geometry contract.
4. Evaluate inferred geometry against scenario ground truth without weakening enforcement.

Prompt or model compliance is never sufficient to authorize motion. Deterministic trajectory validation remains authoritative.

### 6.2 Window Selection And Sequencing

Begin with windows and panes already present in scenario ground truth. Implement reachability, selection, and sequencing against those objects. Replace ground-truth detection with pointing, perception, or reconstruction providers only after job behavior is reliable.

The first sequencing policy should remain inspectable. Prefer a simple cost function over a learned optimizer until scenario results show a material limitation.

### 6.3 Alignment

Represent alignment as a bounded target pose and approach vector. The alignment provider does not emit raw actuator power. Runtime validation owns:

- Proposal freshness and confidence.
- Joint and workspace limits.
- Swept-volume collision checks.
- Stability margin.
- Contact-speed and force limits.
- Abort and back-off behavior.

### 6.4 Cleaning

P0 cleaning quality means geometric coverage and correct workflow, not validated dirt removal. Record the cleaning-head path over pane geometry and use it to determine coverage gaps and second-pass decisions. Detailed water flow, dirt, streak, brush-compliance, and real glass quality remain physical validation work.

### 6.5 Stability And Wind

Store feasibility parameters in versioned configuration rather than source-code constants. Every evaluation artifact should identify the parameter revision used. Unknown or estimated parameters carry uncertainty ranges and conservative defaults.

Use property-based tests for monotonic and invariant behavior, and fixed numerical fixtures for independently checked geometry and moment calculations.

### 6.6 Supervision And Recovery

P0 represents supervision as commands and scenario events rather than an operator application. Support pause, resume, abort, E-stop, exception approval, skip, manual fallback, and operator notes through typed runtime interfaces. A local or remote UI consumes these interfaces later without redefining authority.

### 6.7 Telemetry And Evidence

Use append-only structured events with stable event names and context identifiers. Mirror each emitted event to `structlog` for persistent JSONL application logs, including the deterministic event sequence and simulation timestamp. P0 stores application logs and deterministic runtime-event artifacts under `logs/`; the append-only event stream remains the reproducible evaluation artifact, with `runtime.run_started` marking each run boundary. A database, fleet service, dashboards, accounts, and retention service are P2 platform decisions.

### 6.8 AI/ML Providers

Use providers in this order:

1. Oracle provider using scenario ground truth.
2. Recorded/replay provider for deterministic regression.
3. Stub separately executed worker to validate serialization, latency, failure, and process boundaries.
4. Actual pointing, VLA, perception, or reconstruction experiment selected by measured capability gaps.

This ordering validates autonomous mission behavior before model quality is available while preserving the final safety boundary.

### 6.9 Procedural Residential Environments

Separate the neutral scene description from Genesis materialization. The
generator owns coherent site topology, semantic ground truth, difficulty
controls, and deterministic placement. The Genesis adapter owns simulator
entities, materials, contacts, and rendering. Policy code consumes the same
stable pane, approach-pose, obstacle, surface, and site-region contracts used
by hand-authored scenarios.

Prefer compositional grammars and constrained placement over unconstrained
random coordinates. A generated property should look and behave like a
plausible residential work site: surfaces connect, doors and gates remain
meaningful, terrain height changes are supported, clutter has an owning
surface, trees are grounded and participate in occlusion and clearance, the
active property sits inside a credible bounded neighbourhood, and at least one
required task remains executable. The acceptance
suite must cover the complete required asset and hazard catalog collectively;
each individual seed should contain a coherent subset appropriate to its
property layout and difficulty profile.

Do not implement garden diversity as a short enum of complete layouts such as
`LAWN`, `PATIO`, or `DRIVEWAY`. Compose a site from typed regions and explicit
relationships such as adjacent-to, contains, connects, borders, above/below,
and blocks-access-to. Counts and geometry remain bounded for validation and
runtime cost, but the grammar should permit new combinations without adding a
new hard-coded whole-site template. Record unsupported combinations and
generator limits in the versioned capability manifest.

Keep visual diversity distinct from physics claims. P0 may use parameterized
primitive or reusable low-detail assets with material and semantic variation.
Photorealistic domain transfer, production asset scanning, detailed vegetation
physics, deformable soil, accumulated water, and real-world terrain
calibration remain later measured work unless a model experiment demonstrates
a specific P0 blocker.

## 7. Cross-Cutting Definition Of Done

Every delivery milestone must:

- Preserve strong typing under strict `basedpyright`.
- Pass formatting, linting, file-size, and deterministic test gates.
- Add unit tests for deterministic logic and integration tests for the delivered behavior.
- Use fixed seeds and record scenario parameters where stochastic behavior exists.
- Use simulation time rather than wall-clock assumptions in simulation workflows.
- Add or update canonical documentation when contracts or architecture change.
- Emit structured faults and rejection reasons rather than relying on formatted messages.
- Avoid committing secrets, runtime state, generated caches, large simulation output, or model artifacts.
- Include an executable demonstration or evaluation artifact for the feature delivered.

The canonical local quality gate is:

```bash
just check
```

Until the `Justfile` is implemented, use the equivalent commands documented in the [software stack](./stack.md).

## 8. Explicitly Deferred From P0

- Physical firmware and motor-controller implementations.
- Raspberry Pi packaging and board-specific integration.
- UART, USB serial, or CAN production transport.
- Native technician or remote-supervisor applications.
- Fleet platform, accounts, billing, databases, dashboards, and subscription services.
- Physical emergency-stop circuitry and hardware safety certification.
- Production CAD-to-dynamics derivation and parity automation.
- Hardware-in-the-loop and physical parameter calibration.
- Formal sim-to-real transfer validation.
- Photorealistic perception transfer unless a P0 model experiment demonstrates a blocking need.
- Detailed fluid, brush, dirt-removal, streak, or cleaning-quality simulation.
- Physical battery-runtime, water-capacity, weight, and one-person deployment validation.
- Customer-site privacy and production data-retention workflows.

These are not removed from the product. They remain P2 prerequisites for physical trials or commercial operation and should begin only when the P0 policy results justify them.

## 9. Priority Interpretation

Some physical behaviors are P2 requirements in the PRD while their contracts are necessary for P0 simulation. Apply this distinction:

- P0 implements Python contracts, simulated state, deterministic authorization, fakes, Genesis adapters, and policy behavior.
- P2 implements physical firmware, drivers, hardware transports, edge deployment, operator applications, and production services.

Autonomous pane selection is required by the P0 product gate even though learned perception will mature later. An oracle-backed autonomous selector satisfies the initial policy integration need; it does not count as evidence that real-world perception is solved. Learned providers replace the oracle through the same contract and receive their own capability evaluations.

## 10. Recommended Starting Point

Begin with Milestone 1 on `feature/p0-robot-runtime`. Stop the first implementation pull request at one bounded drive command flowing through the complete typed runtime path, plus rejection of the same command in unsafe modes. This establishes the state, time, command, environment, safety, and telemetry seams required by every later feature without prematurely building the full robot.
