# Simulation Architecture

Status: Draft
Date: 2026-06-29
Owner: Maksym Riabov
Related document: [PRD](../../product/prd.md)
Hardware companion: [Hardware Architecture](../../hardware/architecture.md)
Robot runtime companion: [Robot Runtime Architecture](../robot-runtime/architecture.md)
Policy companion: [Robotic Policy Architecture](../robot-policy/architecture.md)
AI/ML companion: [AI/ML Architecture](../ai-ml/architecture.md)

## 1. Genesis Simulator

Use Genesis simulator for verification and iteration before risky real-world tests.

The first implementation iteration is software-only and treats Genesis as the primary execution environment. Its reference target is a fully autonomous end-to-end job inside a validated simulated operating domain under human supervision, without routine human driving or per-pane confirmation. It requires no physical robot hardware; physical prototypes and hardware-in-the-loop verification follow in later iterations.

Wind is a high-priority, field-trial-blocking simulation axis. The first simulator does not need CFD; it should apply equivalent distributed forces along the mast plus concentrated brush/camera-head loads using realistic mean, gust, direction, timing, uncertainty, and latency profiles.

Simulation should cover:

- Chassis movement near house terrain.
- Narrow side-gate and passage traversal with attached/detached mast, constrained steering, protrusions, cross-slope, and clearance uncertainty.
- Grass, rocks, paving, gravel, steps, and kerbs.
- Pole extension and cleaning-head contact.
- Stabilizer leg deployment.
- Front-leg angle/extension variants across the provisional `30-45°` forward-outward support geometry.
- Cars and protected obstacles.
- Steady and unstable lateral wind/load disturbance, including street-channelled flow, gust rise/duration, repeated gusts, and rapid direction changes.
- Hose drag approximations.
- Sensor latency.
- Network latency.
- Camera occlusion or degraded visibility.

The simulator does not need perfect photorealism at first. It needs to expose failure modes and let the team test safety logic under realistic timing and geometry.

### 1.1 P0 Genesis Robot Model And Motion

P0 requires both the robot and its movement. An accepted drive command,
incremented simulation clock, changed task-localization field, colored chassis
box, decorative wheel, or directly assigned body/joint state cannot substitute
for a represented mechanism moving in Genesis.

The canonical P0 robot is one free articulated URDF entity. Its visual assembly
contains the chassis, four wheel/tyre and hub assemblies, mast yaw base,
trunnion/elevation mechanism, visible actuator depiction, nested telescopic
stages, cleaning head/brush, two stabilizer legs and feet, and the four camera
roles. Every part used to propel, support, contact, collide with, or constrain
the robot has active collision geometry plus the joint and inertial properties
needed by the claimed behavior. Purely visual housings remain explicitly
visual-only. Visual geometry may be more detailed than conservative collision
geometry, but both representations must be reviewed together.

[Decision 0006](../../decisions/0006-genesis-p0-robot-model-and-drive.md)
selects a four-wheel differential/skid-steer abstraction for P0. Each wheel is
a collidable rigid link on a continuous revolute joint. Equal left/right pair
targets produce straight motion; differential pair targets produce forward
curves. P0 does not require or claim zero-radius turning, suspension, deformable
tyres, calibrated slip, or production drivetrain fidelity.

After reset and initial placement, wheel-joint actuation and rigid contact are
the only accepted causes of chassis displacement and heading change. The
chassis boundary measures forward/reverse translation, curved left/right
heading, stopping, wheel contact, collision, body height, roll/pitch, and
deterministic replay from Genesis state. A free-base state/velocity setter or a
hidden driven primitive may remain a clearly named fixture, but cannot provide
navigation, terrain, traction, stopping, or collision evidence. Localization is
an observation/estimate of body motion, never the mechanism that moves a task.

The working assembly boundary also requires stabilizer deployment and mast yaw,
elevation, extension, and retraction to progress through multiple Genesis steps
under bounded joint controllers. The visible feet, yaw stage, trunnion,
actuator depiction, nested mast stages, cleaning head, camera, and their active
collision shapes remain connected and coherent through minimum, intermediate,
and maximum poses. Direct joint assignment is permitted only for reset fixtures.

The Genesis adapter exposes mounted geometry without leaking simulator link
indexes. In addition to the measured cleaning-head pose, it publishes an ordered
world-frame centerline sampled at the five physical elastic bend stations and
the descendant cleaning head, with simulation timestamp, validity, structured
faults, and a bounded position error. This observation is taken after the
current Genesis step, so gravity, contact, hose/reference load, and deterministic
wind deflection are present. Policy clearance must use this measured curve; a
nominal rigid axis or inverse-kinematics endpoint is planning input only and
cannot establish flexible-mast clearance.

The cleaning head separates its rigid articulated backing from its brush
medium. A low-polygon tufted surface makes the brush visible without rendering
individual filaments. Cleaning-capable scenes add one coarse
`gs.materials.PBD.Elastic` volume, attach its backing-layer particles to the
rigid `cleaning_head` link, and leave the exposed particles compliant through
the pinned default rigid-PBD coupling. The initial P0 limit is 500 particles per
robot; R4 also enforces a `0.030 s` median CPU step-time ceiling and `128 MiB`
added peak-RSS ceiling on its named paired benchmark. Drive/navigation-only
scenes may record `visual_only` and omit the PBD entity, but only
`soft_contact` supplies brush-contact or cleaning-execution evidence.

Delivery deliberately separates physics from application plumbing:

1. model and visually review the complete runtime robot;
2. make its wheel and articulation joints work in minimal direct Genesis
   demonstrations;
3. prove low-resolution compliant brush contact and recovery within the compute
   budget;
4. bind the already working controllers and brush mode to simulator-neutral
   runtime commands; and
5. rerun downstream cleaning and navigation.

No general telemetry, report, CLI, or scenario framework is a prerequisite for
steps 1 through 3. Each batch emits only the actual Genesis renders/motion
sequence and measured state needed by its acceptance criteria. A full-model or
controller digest change invalidates the corresponding visual/motion review.

This boundary is reopened under
[`M3-R1`](../../development/tasks/p0-genesis-robot-mobility.md). It validates a
bounded P0 simulator model, not physical motor sizing, firmware, encoder loops,
calibrated tyre or actuator response, production CAD parity, or sim-to-real
transfer. Those remain P2.

## 2. P2 Sim-To-Real Transfer Readiness

Simulation transfer readiness is P2 productionization work. It follows validation of the robotics policy and precedes any claim that autonomy is ready for physical deployment. The objective is to make transfer to hardware a bounded calibration and integration exercise rather than a redesign of policy, runtime, safety logic, or scenario coverage.

The gate has two stages. Before hardware exists, **transfer preparedness** requires shared contracts, parameterized uncertainty, calibration hooks, realistic disturbances, and measurable predictions. Once bench or prototype hardware exists, **transfer validation** replaces estimates with measurements and tests those predictions. The first stage should make low-surprise transfer a strong engineering expectation; only the second can provide evidence that the expectation is correct.

Sim-to-real transfer cannot be assumed solely because behavior succeeds in Genesis. Before physical autonomy is treated as transfer-ready, the simulator must provide:

- The same typed observations, commands, state-machine transitions, safety gates, controller semantics, coordinate frames, and timing contracts used by the physical runtime.
- Parameterized mass, center of mass, inertia, actuator response, joint compliance/backlash, wheel-ground interaction, stabilizer and brush contact, mast deflection, hose load, wind disturbance, and sensor behavior.
- Uncertainty distributions and randomized runs for parameters that are not yet measured, including latency, noise, dropouts, friction/contact variation, terrain, load, and weather.
- A system-identification and calibration workflow so bench and prototype measurements update versioned parameters without changing policy behavior or bypassing safety contracts.
- Quantitative comparison metrics and allowed reality-gap tolerances for trajectories, stopping distance, actuator response, contact force, support load, stability margin, energy use, and fault/recovery behavior.
- Hardware-in-the-loop and recorded-data replay where simulator-only execution cannot validate firmware timing, sensors, actuators, perception, or communication behavior.
- Perception-domain coverage realistic enough for the tested policy. Photorealism is required only where measured perception transfer depends on visual appearance; geometry, timing, dynamics, and failure fidelity remain mandatory regardless.

The complete transfer gate is passed only when representative physical measurements fall within the documented simulation prediction intervals or the mismatch is explained, recalibrated, and revalidated. Until then, simulation results guide design and de-risk testing but do not by themselves authorize physical operation.

## 3. P2 Paired CAD And Dynamics Models

The current policy simulator needs a versioned parametric dynamics model, but production-grade CAD derivation, automated CAD parity, and physical calibration are P2. The requirements below apply when transfer productionization begins.

Maintain two coordinated robot representations with different responsibilities:

1. **CAD assembly:** the engineering authority for manufacturable geometry, packaging, interfaces, clearances, part revisions, and drawings.
2. **Derived dynamics model:** the simulation authority for link/joint topology, joint axes and limits, mass, center of mass, inertia, actuator limits, collision geometry, contact parameters, and named sensor/tool frames.

Genesis supports articulated rigid-body loading from both [URDF/Xacro](https://genesis-world.readthedocs.io/en/latest/api_reference/options/morph/file_morph/urdf.html) and [MJCF](https://genesis-world.readthedocs.io/en/latest/api_reference/options/morph/file_morph/mjcf.html). Select one canonical dynamics format after fixed CPU/headless comparisons load both candidates and verify stable link/joint names, primitive collision geometry, joint/actuator behavior, contact stability, reset determinism, and maintenance cost; do not maintain independent URDF and MJCF models by hand. URDF/Xacro is the initial interoperability candidate, while MJCF should also be evaluated for simulation-specific expressiveness. Both formats can describe primitive collision geometry, so numerical robustness is expected to depend more on collision shapes, inertial data, contact parameters, and solver configuration than on the file extension alone. The decision must account for the Genesis behavior and limitations of the versions actually pinned by the project.

Derive dimensions, frame transforms, and visual geometry from CAD wherever the export is reliable, then deliberately simplify the physics representation. The dynamics model should not use detailed CAD meshes as its default collision representation. Prefer boxes, cylinders, spheres, and other simple supported primitives, with small convex approximations only where primitives are inadequate. Detailed CAD-derived meshes may remain as non-colliding visual geometry. Fixed representative contact scenes must compare primitive/convex collision proxies with detailed mesh collision for build cost, step cost, contact stability, penetration, and memory before claiming the simplified representation is better.

The two models may intentionally differ in geometric detail, but not silently in behaviorally important parameters. Keep a versioned derivation manifest or equivalent export configuration containing stable link/joint/frame names and the source revision. At minimum, automated parity checks should compare:

- Overall dimensions and coordinate conventions.
- Link/joint hierarchy, joint origins, axes, directions, travel limits, and zero poses.
- Total and per-link mass, center of mass, and inertia tensor against CAD estimates and later physical measurements.
- Wheel radius/track, stabilizer contact points and deployment geometry, mast stage lengths, and cleaning-head tool-center frame.
- Contracted, partial, and full-extension poses and the resulting support polygon and center of mass.
- Actuator effort, velocity, acceleration, and other limits used by simulation and deterministic safety software.
- Visual-mesh and collision-primitive transforms.

Any manually tuned simulation-only parameter or geometry simplification must be documented with its reason and calibration evidence. Simulation runs used for design or field-trial gates should record the CAD revision, dynamics-model revision, Genesis version/configuration, and parameter-set revision so results are reproducible.

## 4. Real-World Latency Requirements

Verification must include real-world latency, not ideal local-loop assumptions.

Latency sources:

- Camera exposure.
- Frame capture.
- Encoding.
- Local network.
- Cellular uplink.
- Cloud inference.
- Remote supervisor UI.
- Command return path.
- Robot-agent processing.
- Firmware command cycle.
- Actuator response.

For any action path, define whether it is:

- Real-time local control.
- Remote-assisted control.
- AI/ML proposal.
- Async reasoning.

Only real-time local control should be allowed to depend on tight latency. Remote AI/ML should propose bounded targets or plans, not require sub-frame control authority.

## 5. Scenario Suite

Minimum simulation scenarios:

- Complete a representative end-to-end autonomous site job: infer the semantic site region, identify and sequence reachable windows, navigate between them, position and stabilize, align and clean panes, evaluate completion, handle exceptions, and finish in a safe in-region state under human supervision without routine human control.
- Clean normal upstairs pane on flat paving.
- Traverse the provisional `0.8 m` narrow-passage case with the mast contracted at its validated elevated travel pose, including a gate-post protrusion and a stop/reverse decision.
- Clean pane with car parked near stabilizer zone.
- Drive near grass edge.
- Detect large step and avoid it.
- Detect debris near chassis path.
- Pole extended with wind disturbance.
- Partial and full extension under lateral ramp/step gusts, repeated gusts, direction reversal, and turbulent street-channel profiles.
- Lateral gust combined with sudden brush-contact loss and a commanded pause/retraction.
- Heavy-mast cases with optional mast-tip upward unloading, lateral counterforce, and combined/vectoring thrust, including the thrust unit's added tip mass and drag.
- Partial thrust, saturation, delayed or incorrect response, and sudden total thrust loss at the least favorable point in a lateral gust; verify that deterministic safety logic preserves the validated failure margin and recovery trajectory.
- Wind estimate delayed, stale, or under-reading while mast/support load sensing detects the actual disturbance.
- Hose drag from side.
- Low-confidence window detection.
- Poor camera visibility from water spray.
- Remote latency excursion beyond the configured command-validity budget.
- Network loss during assisted alignment.
- Autonomous or remote-assisted trajectory attempts to leave the inferred semantic site region.
- Localization confidence degrades near a driveway exit or public footpath and the robot must stop inside the boundary buffer.
- Rare reach case remains blocked until local manual transit occurs and the system automatically reconstructs a valid new semantic work region.
- Stabilizer leg proposed into obstacle.
- Cleaning-head over-threshold force transient near a frame.

### 5.1 P0 Procedural Residential Environment Generation

P0 requires a family of generated residential sites, not only hand-authored
flat test scenes. Generation should make policy and safety behavior measurable
across ordinary property variation while remaining deterministic,
simulator-neutral, inspectable, and cheap enough for regression tests.

#### 5.1.1 Generation Boundary

The generator produces an immutable neutral scene specification before Genesis
entities exist. The specification owns:

- Local site-frame dimensions and height-aware terrain.
- Buildings, lots, facades, doors, windows, panes, and structural context.
- Surface regions, paths, access connections, walls, fences, gates, steps,
  stairs, kerbs, slopes, drops, and irregular ground.
- Trees and other vegetation, garden regions, vehicles, residential clutter,
  protected objects, obstacles, and stabilizer exclusions.
- Bounded neighbourhood context including adjacent property lots/buildings,
  road and footpath segments, verges, parked vehicles, and street
  infrastructure.
- Stable semantic identifiers, ground-truth geometry, reachability labels,
  qualified robot spawn candidates, approach poses, stay/no-go regions, and
  the safe completion pose.
- Seed, generator revision, asset-catalog revision, difficulty profile,
  generation decisions, and required coverage tags.

Every serialized geometry union carries an explicit geometry discriminator.
Round-tripping a neutral manifest must preserve the exact box, gable-prism,
hip-roof, or polygon-pane type and its complete manifest digest; a loader may
not infer a generic box merely because fields overlap.

Each neutral scene also carries versioned task-source truth for its exact target
pane denominator, expected manual-pane count, hose-connected or tank-reserve
water mode, and any replayable simulation-time occupied-site change. Dynamic
changes name the compiled affected objects, invalidated evidence classes, and
expected safe response. These records supply later dataset generators but are
not policy-visible observations and do not substitute for Genesis execution,
task-oracle qualification, or motion-backed trace evidence.

Coverage tags are requests and index keys, not proof. Qualification derives
coverage from typed predicates over the compiled geometry, ownership and region
relationships, materials, task state, and reviewed assets. Each passing item
records the predicate, matching semantic IDs, seed, and revisions. A requested
tag with no matching evidence fails instead of appearing in a successful
coverage report.

Residential site topology is a typed, deterministic neutral contract, separate
from Genesis: it samples the settlement family, lot dimensions and placement,
setback, public street/footpath/verge/kerb arrangement, neighbouring dwellings,
boundary, drive, and gate form. The active customer lot and autonomous
stay/no-go regions are derived from that topology. Public and neighbour context
is explicitly owned and remains outside autonomous authority and target-pane
selection; visual context cannot become task authority through a renderer or
tag alone.

Garden composition is stored as compiled rooted regions plus per-object
placement evidence. Each placement names an owning region, typed supporting
material, content category, and access connection intent. Validation rejects a
missing owner, material mismatch, silent access blockage, or an object centre
outside its owning region before Genesis materialization.

Each accepted business-job scene also owns an immutable task oracle. It names
qualified robot spawn candidates, one deterministic default spawn, the safe
completion pose, work-region boundary, target windows and panes, candidate
routes, cleaning-base and approach poses, protected objects, water mode and
hose/tank constraints, expected reachable/manual/skip outcomes, and the
geometry or safety evidence for those outcomes. A spawn candidate has a stable
semantic ID and `T_site_chassis`: XYZ translation in metres plus a normalized
XYZW quaternion in the local site frame. Its qualification is bound to the
robot-description revision and initial configuration used for the check,
including zero initial linear/angular base velocity and mast, joint and
stabilizer values keyed by stable semantic actuator IDs in their declared SI
units, plus the initial operating mode. Qualification uses the complete
reset-state robot geometry and rejects unintended penetration or contact,
unsupported or unstable placement, task-region/site-boundary escape, and lack
of the profile-required safe route or retreat. Intended wheel/terrain and
declared support contacts remain required rather than being treated as
collisions. Spawn suitability is distinct from a
cleaning-base pose: an exception scene may deliberately have no valid cleaning
base while still requiring a safe spawn from which the robot can observe, stop,
retreat, or report the exception. Reachability is derived from connected
access, collision clearance, terrain support, stabilizer placement, mast
workspace, and pane geometry; it is not an unsubstantiated boolean label. The
oracle defines eligible, required, manual, and skipped pane denominators so M21
reliability and M22 qualification metrics remain comparable across generated
sites. Immutable site/task digests and split reservations keep training,
development, validation, prior failed qualification, and current
sealed-qualification evidence disjoint.

Spawn selection occurs only after the scene's final terrain heightfield and
terrain-mounted object geometry have been compiled. The generator receives
that support compilation through a simulator-boundary callback, then samples,
qualifies, and serializes the spawn once. A later loader may validate the
recorded pose but must not discard it and choose another pose. At-grade lawn,
drive, path, and hardscape records describe terrain material and ownership;
they do not become duplicate rigid colliders that reject a footprint supported
by the single native terrain.

Occupied-site changes are fixed-seed scenario inputs expressed in simulation
time. Supported door/gate, vehicle/bin, vegetation, or clutter changes preserve
semantic identity, invalidate affected route/reachability/visibility evidence,
and declare the expected replan, skip, stop, or intervention result. They do not
expand the semantic operating region or depend on wall-clock time.

After neutral validation, a one-way compiler emits the generated OpenUSD
environment stage and its sidecar semantic/geometry/interaction mapping. Genesis
materialization consumes those artifacts inside
`src/robot_cleaner/simulation/genesis/`, while native height-field terrain and
the URDF robot retain their existing paths. The adapter owns simulator entities,
collision shapes, materials, contacts, cameras, rendering, USD/Genesis
conventions, and the final prim/entity mapping, but it does not redefine
semantic identities or scenario truth. The generator, policy, runtime, and
evaluation code must not import Genesis or `pxr` APIs.

The delivered runtime bundle is closed before backend initialization. Its
versioned simulator-neutral sidecar carries the exporter revision, canonical
semantic inventory, resolved-stage inventory digest, and both schema revisions.
A separate versioned asset closure records every authored reference, resolved
file location, and exact content digest in canonical order; its recomputed
resolver-context digest binds that resolution mapping to the bundle. Admission
verifies the root artifacts, sidecar claims, closure metadata, and every closure
member before Genesis can start. Stage traversal and resolved-geometry parity
remain inside the OpenUSD/Genesis loader boundary rather than introducing
`pxr` into the neutral factory.

`src/robot_cleaner/simulation/openusd/` is the only project package outside the
Genesis adapter allowed to import `pxr`; it owns deterministic stage export,
resolved-inventory calculation, and sidecar validation but imports no Genesis
API. `src/robot_cleaner/simulation/genesis/` owns USD/native-primitive import and
runtime mapping. Static boundary tests reject `pxr` or Genesis imports outside
those respective paths.

#### Numeric Scene Compute Boundary

The immutable typed specification is the control and serialization contract;
it is not the representation for scene-scale computation. Geometry validation,
broad-phase collision, bounds, terrain, visibility, and batch evidence cross
once into contiguous NumPy buffers such as `[object, xyz]`, `[object, min/max,
xyz]`, index vectors, and boolean masks. Kernels operate on those buffers with
broadcasting, indexed reductions, or an existing native numerical primitive.
They construct typed evidence only for the sparse accepted output or named
failure set.

The compute boundary therefore uses a structure-of-arrays layout and caches
derived immutable values for the duration of the compilation/query pass. It
does not perform repeated `SceneObject`/Pydantic equality, transformed-bound
construction inside pair loops, or Python `for first ... for second ...`
scans across the scene. Dense pair matrices are acceptable for the current
bounded scene scale when their memory is measured; larger populations use a
vectorized broad phase, tiling, or a spatial index before exact kernels. Typed
Python remains required at public boundaries, while vectorized numeric code is
the expected, maintainable implementation inside hot paths.

#### Physics Participation Boundary

Entity existence, renderability, and physics participation are independent
decisions. Genesis entities used for shaded, segmentation, semantic-ID,
material, normal, edge, bounds, visibility, or camera evidence are
collision-disabled by default. This includes environment geometry and native
terrain in camera-only review scenes. Selecting `KinematicEntity` prevents
dynamic integration but does not, by itself, prevent Genesis from constructing
collision meshes, SDFs, inertial fallbacks, convex hulls, or contact data; the
adapter must disable collision explicitly.

Collision is enabled only for an observable requirement that depends on it:
contact, support load, rigid motion, terrain traversal, navigation clearance,
collision-proxy fit, or simulator/runtime collision parity. The owning test or
evaluation names that requirement. It materializes only the necessary
colliders, using native primitives or conservative low-complexity proxies where
the claim permits them. A render portfolio does not inherit collision merely
because the corresponding production object is physically collidable, and a
diagnostic collision-role colour pass may be derived from declared roles
without constructing the physical representation. Actual collision evidence
remains a separate measured run with the relevant colliders enabled.

The current CPU Rasterizer review path uses a checked-in panoramic overcast-sky
asset only to replace its flat background in exported review images. It is a
visual post-composite: it supplies neither environment lighting nor geometry,
collision, terrain, sensor, or safety input. A future photorealistic/Nyx
evaluation path may use an HDRI environment map, but must declare its lighting
and visual-transfer assumptions separately from the neutral scene truth.

The active house is an architectural shell, not a decorative building asset.
The neutral geometry records structural walls with explicit apertures, panes,
frames, sills, doors, pitched roof members, bays, porches, and entrance steps.
These metric collidable members remain authoritative when a later visual mesh
or PBR material is overlaid.  Orientation is part of the neutral collision
geometry for sloped roofs and angled architectural members; it is not an
adapter-only render transform.

The neutral specification also carries versioned visual-asset, render-mesh LOD,
surface-profile, texture-set, UV-transform, lighting-profile, renderer-profile,
and provenance references. These remain distinct from physical material,
collision geometry, interaction role, traversability, and cleanability. The
OpenUSD compiler maps those declared choices to generated prims, reusable asset
layers, references, parity-approved instances, selected variants, material
bindings, render purpose, and collision/physics declarations. The Genesis
adapter resolves the stage through the supported USD and Genesis
surface/texture APIs without making rendering vocabulary part of policy
contracts.

M8 uses OpenUSD according to [Decision
0004](../../decisions/0004-aggregate-scene-composition.md): USD is the generated
compiled 3D environment delivery format, not the canonical procedural, task, or
policy model. The typed neutral specification, asset catalog, task oracle, and
validation evidence remain authoritative. The stage is not hand edited or
reverse-imported; a versioned sidecar maps stable semantic IDs to prim paths,
source and derived digests, interaction roles, and Genesis outcomes. M8 defines
no custom USD schema. Missing/extra prims, mapping collisions, stale references,
unsupported features, or neutral/USD/Genesis transform, bounds, material,
visibility, and collision-role disagreement fail closed.

The compiler emits stable prims and references in semantic-ID order and records
a canonical resolved-stage inventory digest independent of incidental USDC
serialization metadata. Small fixtures and review evidence may retain USDA;
USDC is a derived cache for larger runtime stages. Prepared low-resolution GLB
meshes remain the portable asset-pipeline output and are deterministically
converted into referenced USD asset layers with parity evidence rather than
maintained as separately modelled copies.

Each materialized-geometry semantic ID owns one stable semantic root prim and
all of its visual/collision/member child prims. Non-geometric region, task,
spawn, route, and evidence IDs remain manifest-only. Multiple semantic roots may
share a batched Genesis entity only when the sidecar retains an unambiguous
per-root subgeometry/runtime locator; one Genesis entity per semantic ID is not
required. Native USD instancing remains disabled until fixed tests prove that
the pinned Genesis importer preserves this mapping, geometry, materials,
collision behavior, and measured cost.

OpenUSD is also not a requirement to abandon efficient native primitives. The
pinned Genesis parser preserves supported USD primitives, including mapping
`UsdGeom.Cube` to native box geometry. For mixed interaction roles or measured
primitive preservation, the adapter may enumerate the resolved stage and use a
shared geometry-form loader such as `gs.morphs.Box` rather than blindly calling
`scene.add_stage()` for the whole stage. This remains one USD/sidecar-driven
importer; semantic objects cannot bypass the compiled stage through independent
materialization code.

`ResidentialGenerationProfile` is the supplied input contract for scalable
generation. It declares allowed building forms, required and optional frontage
features, a bounded optional-feature count, difficulty, and optional source
provenance. A seed selects one permitted form and feature subset, records those
decisions in the manifest, and produces one valid neutral specification. The
checked-in Dublin and Tralee profiles are fixed regression anchors derived from
the supplied frontage images. O9 neighbourhood profiles likewise derive
composable street and external-context axes from the supplied [Dublin
street](../../research/procedural-environments/dublin-residential-streets/README.md)
and [Tralee
street](../../research/procedural-environments/tralee-residential-streets/README.md)
references. These profiles are not one-off scene templates and do not restrict
a caller from supplying a broader profile and generating a thousand or more
reproducible variations. The checked-in
`config/procedural-environments/suburban-mixed-v1.json` is a representative
external profile input.

Neighbourhood generation is mostly fixed by reviewed layout variant. A seed may
select bounded appearance, spacing and occupancy choices, but it does not grow
an unbounded procedural city. All generated public and neighbour context is
neutral `KINEMATIC_VISUAL` geometry outside the task interaction envelope;
complete world bounds, rather than object centres, own that classification.
Context that touches or crosses the envelope is invalid until its owning
profile promotes it to an appropriate physical interaction role. Parked visual
context is never eligible for task dynamic-change events. Supported box, roof
and vegetation geometry is compiled into one collision-free kinematic aggregate
for simulation materialization, or a small number of material-grouped
aggregates for visual review. The neutral manifest retains every semantic
object; repeated context does not trigger one mesh parse and one Genesis entity
per semantic object.

The production O9 topology places five seeded neighbour properties on each side
of the customer property along its row. The opposite street edge is either a
bounded public green or another seeded house row. One continued street assembly
owns road, kerb, verge, footpath, markings, drainage, traffic-calming and utility
context across that bounded span. Context properties do not recursively create
their own neighbourhoods.

A context property reuses the existing residential exterior grammar with a
stable child seed derived from `(scene_seed, semantic_property_id)`. It is then
compiled to a context LOD: exterior house geometry plus simple lot, drive and
boundary cues are retained; interiors, target/task state, dense grass, detailed
backyard clutter and unnecessary active-property contents are removed. Pane
objects become non-target glazing, ownership becomes `neighbour`, reachability
is cleared and every retained object becomes `KINEMATIC_VISUAL`. Genesis
aggregation happens after this neutral semantic variation and therefore cannot
make the source properties identical.

All properties in one row share one ground datum. A street profile constrains
house forms to a coherent height/storey family and deterministically assigns
the canonical height band to 70--90% of the row; only the bounded remainder may
use compatible height variants. Seeded material/texture selection is limited to
reviewed shared catalog entries. A seed never implies texture diversity that is
absent from that catalog, and per-house texture allocations are forbidden.

#### 5.1.2 Residential Composition

M8 follows [Decision 0004](../../decisions/0004-aggregate-scene-composition.md):
procedural aggregates, rooted region trees, and imported asset leaves compile
into a flat immutable scene. It does not model every semantic element as a peer
in one universal graph.

A house aggregate owns facades/walls, roof, extensions, doors, and window
assemblies through an acyclic containment/attachment hierarchy. A window
assembly owns its bounded internal frame/pane/member graph. A garden or front
yard owns a rooted containment tree of zones and regions; adjacency, shared
boundaries, visibility, and ordinary connectivity are derived from compiled
geometry, while intentional gate/door/step/path connections reference named
anchors. Vehicles and similar reusable objects are imported catalog leaves, not
procedural component classes. The same applies to shovels, tyres, benches,
tools, toys, garden furniture, and other ordinary clutter.

The house shell starts at its lowest physical floor and declares an ordered
stack of named floor elevations in the shared terrain coordinate frame. Doors
and facade openings reference those levels; the principal entrance may belong
to any declared level. A raised entrance therefore does not raise the shell or
turn the lower storey into a foundation plinth. Its access stair or enclosed
stair extension joins the terrain-supported approach to the named entrance
level, while lower-ground apertures remain ordinary structural facade openings.
Adjoining buildings use the same grounded level stack and cannot inherit an
unsupported elevated door without their own declared access structure.

All categories compile to the shared geometry contract. Bounds, broad-phase
occupancy, compound extents, and spatial-index entries are derived centrally
from geometry plus transforms; semantic kinds never supply handwritten bounding
boxes or select generic geometry algorithms. Imported assets provide data
manifests containing verified scale/origin, mesh/material references,
provenance, optional generic collision proxies, and anchors. CSG or mesh booleans
may remain private to an aggregate compiler but are not public component
contracts, and no equivalent BRep is required.

Imported assets pass through one versioned normalization and decimation pipeline
that produces aggressively simplified runtime meshes. Reachable or protected
clutter defaults to using the same runtime mesh for rendering and collision, so
failed avoidance remains physically observable. A still-coarser conservative
proxy from the shared primitive/convex vocabulary is optional when measured
collision cost or unreliable mesh behavior requires it. Bounds and any proxy-fit
evidence derive from processed geometry. Provably unreachable visual context
omits physics geometry under the interaction-role rules.

M8 asset acquisition and distribution follow [Decision
0005](../../decisions/0005-m8-cc0-asset-sourcing-and-distribution.md). During the
current non-commercial PoC, the preparation tooling selectively acquires
manifest-named CC0 assets from Poly Haven, supplements residential surfaces from
ambientCG, and uses individually verified CC0 gap assets or project-authored
generic models where necessary. Accepted sources must be realistically
proportioned and materially coherent; Kenney, Quaternius and comparable
stylized/toy-like packs are excluded even from `ci_fast` and distant context.
They may be used only by isolated non-evidence loader/unit fixtures that the M8
generator and render profiles cannot select. The acquisition pipeline does not
mirror an upstream catalog. The processed, visually reviewed GLB/texture/HDRI
pack is distributed through a private project-owned Cloudflare R2 bucket.
Git-tracked lock manifests bind logical paths to immutable content-addressed
object keys, byte sizes, hashes, provenance, licenses, and preparation revisions.
Runtime and always-on tests never query marketplace APIs or R2; tiny fixtures
remain local and a complete pack is fetched and hash-verified only by an
explicit setup, render, or evaluation command. Distributed catalog entries
declare whether their relative paths are producer-working-directory-relative or
materialized-pack-root-relative. The O8 publisher rewrites the latter form into
the lock, and the consumer resolves it only after the complete locked closure is
materialized. Missing or corrupt cache content fails the consumer and never
invokes acquisition, Blender export, normalization, or decimation as a fallback.

The explicit O8 preparation command may authenticate to BlenderKit for a
manifest-pinned CC0 gap asset. It resolves the signed source URL in memory,
verifies the `.blend` byte count and SHA-256, invokes an external Blender binary
headlessly to export GLB, then enters the shared normalization and decimation
path. The acquisition lock records public identifiers, source/runtime hashes and
the Blender version, but not credentials or signed URLs. Successful preparation
moves source/intermediate files into an ignored provider/revision review cache
and records its path in the lock. Those files are deleted only after explicit
approval of the simplified mesh. Blender remains outside the uv project
environment and all ordinary CI tiers.

The catalog boundary records asset origin separately from its consumer profile.
Project-authored lightweight assets may be selected only by the explicit
`CI_FIXTURE`, `QUICK_PIPELINE_REVIEW`, or separately labelled
`SYNTHETIC_TRAINING` profiles. They test preparation, hashing, axis/material,
OpenUSD, loader and render plumbing without making a realistic-scene claim.
`M8_RUNTIME`, `M8_REVIEW`, `PERCEPTION_EVAL`, and `ENV_012` require imported,
pinned CC0 entries and fail closed when any selected family resolves to a local
fixture. A quick fixture render is diagnostic evidence, never an M8
visual-acceptance portfolio. Synthetic training consumers preserve the local
fixture origin as a dataset/domain label and cannot use those samples to satisfy
realistic-scene coverage or sealed evaluation denominators.

The P0 accepted selector contains 13 required imported families. Van and
wheelie-bin remain optional development families and are not generated or
loaded by accepted M8 runtime, review, perception-evaluation, or `ENV_012`
profiles. Their presence as local fixtures in a development lock therefore
does not block the selected imported catalog, and they never count as accepted
asset evidence.

Selective upstream acquisition uses a curated, hash-pinned manifest and a
scoped temporary workspace. Successful preparation records upstream file URLs
and hashes plus derived runtime hashes, then moves the downloaded source bundle
to an ignored provider/revision review cache. Failed preparation retains its
named workspace for diagnosis. Source deletion follows explicit simplified-mesh
approval, keeping ordinary clones and derived packs source-free while allowing
adaptive decimation without another download. Loose small props
are `DYNAMIC_RIGID` inside the interaction region so robot contact can displace
them; mounted reels and heavy furniture remain static colliders.

Genesis never loads an imported high-detail source mesh. An object inside a
conservative normal/fault/recovery interaction envelope defaults to one
aggressively decimated runtime GLB that both renders and collides. Collision is
required even when avoidance is nominal policy behavior so injected failures can
produce contact, falls, entrapment, and protected-property outcomes. A separate
still-coarser proxy is optional only when measured collision cost or unreliable
mesh behavior justifies it. `KINEMATIC_VISUAL` context alone has no collision or
physics shape. Initial per-family runtime-mesh and optional-proxy ceilings are
versioned by Decision 0005 and enforced before scene build.

Terrain/building coherence is expressed through aggregate interfaces rather
than a universal boolean union: foundations declare footprint, datum, support,
and intentional embedding; doors expose threshold anchors; steps and paths
connect to those anchors; extensions attach to building anchors; garden region
trees respect building and access footprints. These relationships validate
before the scene is flattened and sent to Genesis.

The immutable scene also records composition evidence: the exact compiled object
ID set, anchor-connection evidence, explicit support expectations, intended
exclusive-volume pairs, required clearances, and scoped lot/context bounds.
Validation emits structured reason codes, involved semantic IDs, and numeric
values for invalid polygons, ownership cycles, missing references, failed joins,
support, intersection, clearance, context, or partial-scene failures. Genesis
and policy consumers receive the scene only after this evidence validates.

Use compositional grammars and constrained placement to create plausible
property topology. The minimum generator catalog covers:

- House fronts/facades, varied elevations and storeys, doors, windows and
  panes, recesses, sills, frames, projections, downpipes, vents, and lights.
- Open-ended window assemblies defined by the [procedural window configuration
  requirements](../../research/procedural-environments/window-configuration-requirements.md),
  including varied opening boundaries, pane/frame topology, operation,
  projection/reveal, glazing, state, obstruction, and multi-plane geometry.
- Bungalows, detached and semi-detached houses, suburban rows, deep lots,
  curved boundaries, side drives, conservatories/glazed extensions, and
  corner/estate-road context.
- At-grade, raised, lower-ground/basement, and split-level frontage
  configurations, including stairs, landings, lightwell/lower strips,
  retaining edges, bay windows, porches, canopies, and near-zero setbacks.
- Front gardens, lawns, planted beds, soil, edging, low vegetation, driveways,
  paths, patios, and mixed maintained or irregular garden areas.
- Mature and young trees with grounded trunks, crown/canopy extents, branch or
  mast-clearance semantics, occlusion geometry, protected root/soil regions,
  and optional local root-driven ground irregularity.
- Side entrances and passages, gates, walls, fences, corners, protrusions, and
  narrow attached-mast clearance cases.
- Rear extensions, rear work areas, rear or neighbouring houses, boundary
  structures, and surrounding context sufficient to create realistic
  occlusion and site exits.
- Owner-declared backyard topology and mission coverage from the
  [backyard requirements checklist](../../research/procedural-environments/backyard-requirements.md),
  including access/retreat, split levels, rear glazing, outbuildings,
  vegetation/overhead hazards, utilities, clutter, and protected objects.
- Natural and manufactured stone, paving, concrete, tarmac, compact or loose
  gravel, dirt, mud-risk areas, grass, and planted/soil surfaces with explicit
  traversability and material semantics.
- Flat regions, longitudinal and cross slopes, local undulation, retaining
  levels, kerbs, steps, stairs, and transitions between elevations.
- Parked cars near drive routes, stabilizer areas, facades, and mast
  swept volumes.
- Pots, garden furniture, hoses, cables, drains, tools, toys, storage
  items, debris, and other ordinary clutter that affects motion, visibility,
  cleaning access, or scene credibility. Vans and wheelie bins are optional
  development fixtures outside the P0 acceptance-selected family set.
- A bounded neighbourhood around the customer property: adjacent lots and
  houses, frontages, driveways, walls/fences, streets, footpaths, verges,
  kerbs, parked vehicles, utility poles, streetlights, signs, drains, and other
  ordinary street context that affects boundary inference, occlusion, or scene
  credibility.

Backyard access is a topology and task-eligibility contract, not an assumed
feature of every house. A customer property has zero, one, or two structural
side accesses, with at most one independently identified route on each side of
the house. Access count and protection are separate: either access may be an
operable hinged door or an open passage, so two-access properties may have two
gates. Dense Dublin forms normally use gated side doors. Detached and bungalow
forms may sample an unguarded walk-around route where the house sits in open
land, but rural context does not require the route to be open.

The access plan records every structural passage, its west/east side, stable
route identifier, and optional gate identifier. It separately counts routes
that are executable for the represented robot after clearance, obstacle,
split-level, stay-region, and retreat checks. If that executable count is zero,
rear panes remain part of the physical building and perception truth but are
omitted from task truth: the robot is never assigned inaccessible backyard
window work. A narrow party-wall strip may remain as explicit visual evidence
of why access is impossible; it is not an access point, a gate, or an
executable route.

This is a minimum extensible catalog, not a complete inventory of residential
sites. Add ordinary elements when they materially exercise navigation,
perception, positioning, stabilization, mast motion, or cleaning access.

The fixed acceptance suite must exercise every catalog family collectively.
Each individual site should select a coherent subset based on its property
type and difficulty profile. Requiring every asset in every scene would create
unrealistic density and weaken rather than improve evaluation.

Garden and outdoor-space layout is primarily a rooted region-containment tree,
not a selection from a small set of complete templates or an arbitrary graph.
Region nodes describe geometry, elevation band or height field, surface
material, semantic use, contents, and traversability. Adjacency, boundary
sharing, visibility/occlusion, and ordinary connectivity are derived from
compiled geometry. Only deliberate access, vertical-transition, or intentional-
blockage relationships are stored when derivation alone would lose intent.

Within declared bounds, generation may vary independently:

- Front, side, and rear zone counts and relative extents.
- Polygon shape, orientation, setback, nesting, and subdivision.
- Lawns, beds, trees, hedges, paths, driveways, patios, decks, and mixed
  material patches.
- Sheds, greenhouses, conservatories, pergolas, raised beds, retaining walls,
  clotheslines, compost/storage areas, and water-feature exclusion regions.
- Gates, doors, stairs, steps, ramps, and other connections between zones and
  elevation bands.
- Vegetation, furniture, vehicles, utilities, and clutter populations within
  compatible regions.

Counts and geometric complexity remain configurable and bounded so validation,
OpenUSD compilation/stage loading, Genesis materialization, and CI cost remain
tractable. Those implementation bounds must be recorded in the generator
capability manifest. Adding a new valid arrangement of existing regions should
normally require configuration or grammar composition, not a new whole-garden
template in source code.

Windows follow the same compositional rule. A facade opening owns a validated
frame/pane graph and may combine bounded shape, subdivision, operating,
projection/reveal, glazing, and state primitives. Stable opening/frame/pane
identifiers and exact pane-local-to-site transforms remain independent of the
render mesh. The generator must not silently flatten arches, bays,
conservatories, open casements, or other supported geometry into rectangular
textures.

Decorative grids have an explicit physical class. True divided lights and
exterior surface-applied, bonded, or removable strips are geometric members;
projecting exterior members participate in collision/protected-object checks
and their footprint plus cleaning-head clearance is removed from cleanable
glass. Between-glass strips and printed grids remain visual/perception detail
on a continuous exterior cleaning surface. Visually similar members must not
share cleaning semantics merely because their render assets look alike.

#### 5.1.3 Terrain, Topology, And Placement Validity

Terrain is height-aware and cannot be reduced to a universal `z = 0` plane.
The neutral scene owns exactly one immutable sampled height map spanning its
declared ground footprint, with one origin, horizontal and vertical scale,
dimensions, integral height samples, and content digest. Genesis materializes
that map as exactly one native `gs.morphs.Terrain` entity, so the same scene-base
geometry supplies rendered ground and rigid collision/SDF queries. Road,
footpath, verge, active and neighbouring lots, drive, path, lawn, dirt, gravel,
garden and other ordinary single-valued ground are semantic/material regions of
that one field. They are not separate terrain entities, planes, or supporting
boxes.

House, garden/front-yard/backyard region trees, structures, vegetation,
vehicles, clutter and all other placed content compose and ground on top of the
scene base. Their ownership and surface/material overlays do not create a
second collision-support authority. Building foundations and hardscape zones
are not assumed mutually level: roads and footpaths may carry declared
longitudinal grade/crossfall, drives and paths may slope, and house foundations
remain plumb-supporting level or stepped pads. Grass and unpaved zones may carry
bounded slope and unevenness. Flat display slabs are not an alternative terrain
authority.

The site grammar owns a frontage fall axis from the primary-frontage house-pad
datum toward the connected public-road datum. The house-pad datum is the
support-surface height at the primary entrance approach anchor; the road datum
is the road-surface height where the site-access centreline reaches the frontage
road. Its realized signed macro-grade angle is
`atan2(z_house_pad - z_road, horizontal_distance)`, positive when the house
starts above the road and negative when it starts below. Macro grade is distinct
from requested local severity, local gradient, cross-slope, camber and micro-
relief. The ordinary default fixes
`z_road = base_height`, samples `z_house_pad - z_road` from a versioned zero-
centred truncated normal distribution with default `sigma = 0.5 m` and bounds
`[-1.5 m, +1.5 m]`. For normalized clamped progress `t` along the road-to-house
run, the default macro surface uses quintic smoothstep
`s(t) = 6t^5 - 15t^4 + 10t^3` and
`z_macro(t) = z_road + s(t) * (z_house_pad - z_road)`. The interpolation and
subsequently composed surface-specific relief preserve both endpoints. Concrete, grass,
gravel, dirt and other supported surfaces use distinct recorded relief spectra,
amplitudes, correlation lengths and blending rules rather than one generic
noise function. Relief fades continuously to engineered support zones. The
supported requested local interval is `[-30, +30] degrees`, and every realized
case satisfies `abs(z_house_pad - z_road) <= 1.5 m`. A macro grade may be
realized as a continuous surface, multiple sloped regions, or elevation bands
joined by landings, stairs, terraces and retaining structures; it must never be
silently flattened into a false traversable ramp or stretched into a whole-
frontage cliff. The house remains level and plumb and is not rotated with
terrain. Fixed coverage cases may condition a requested sign, grade band or
transition form, but record that conditioning rather than claiming an ordinary
default sample. Every datum, requested and realized grade, cap, transition type
and derived access/support outcome is recorded in the neutral manifest and
checked against materialized terrain.
All placed objects have a supporting surface or an explicit attachment to an
owning structure. Doors and windows belong to valid facade regions; stairs and
steps connect declared levels; paths and gates connect meaningful regions;
walls and fences follow lot or garden boundaries; clutter remains on an owning
surface unless intentionally attached. Trees have terrain-supported trunks and
declared canopy/branch extents. Neighbourhood roads, footpaths, adjacent lots,
and buildings remain spatially coherent with the active property's frontage
and boundaries.

Generation validates at least:

- Exactly one canonical scene-base height-map ID and content digest, and exactly
  one native Genesis `Terrain` locator after materialization.
- Rejection of a second terrain entity, supporting ground plane/box, per-surface
  terrain body, missing map coverage, or coincident alternative ground support
  at the same elevation.
- Finite, in-bounds geometry and valid polygon topology.
- No unintended solid intersections or floating/unsupported objects.
- Pane containment within its owning facade and stable object references.
- Surface and elevation continuity where a route is declared traversable.
- Required clearance for each declared valid route and approach pose.
- At least one executable task path for nominal profiles.
- Explicit labels for intentionally blocked routes, unreachable panes,
  occlusions, hazards, or exceptions.
- Preservation of semantic boundary buffers and a safe in-region completion
  pose.
- Separation of the active customer property from public roads/footpaths,
  neighbouring lots, and non-target buildings; neighbourhood context must not
  silently become autonomous task space.

##### Terrain Representation And Stability

M8 implements the [terrain and ground-stability
requirements](../../research/procedural-environments/terrain-and-stability-requirements.md).
The neutral scene owns the one residential site height map, profile selection,
semantic surface regions, confidence, support intent, and difficulty bounds.
The Genesis adapter owns mapping region profiles to version-pinned terrain
families, deterministically blending their relief with the site macro surface,
and exporting the exact final height field plus simulator-neutral queries for
height, normal, local grade, cross-slope, roughness, and support suitability.
Horizontal and vertical sampling scales are capability parameters selected
against wheel, stabilizer-foot, clearance, and hazard dimensions; Genesis
defaults are not assumed sufficient.

Validated built-in Genesis subterrain configurations may generate component
relief for regions of the final array. They are offline inputs to one compiled
site height map, not separate runtime terrain patches or entities. The adapter
submits that final array once to one `gs.morphs.Terrain`. The pinned Genesis
family applies across the active lot for every non-flat terrain case; spawn
qualification may not obtain an easier surface by replacing central tiles with
`flat_terrain`. Family amplitude and grade parameters must match the neutral
difficulty contract rather than a renderer-specific approximation. The pinned
Genesis implementation routes `Terrain` through static rigid height-field collision, a
watertight
collision/SDF mesh, simplified visual geometry, procedural
subterrain families, and mesh-to-heightfield conversion. Genesis-local caching,
SDF resolution, mesh indexes, and randomization do not leak into policy
contracts. The manifest records the Genesis seed/options, every region's surface
relief recipe, the single final height-map hash, and the one runtime terrain
locator; the adapter exports materialized samples for deterministic validation
and inspection. The site compiler may blend supported Genesis-generated relief
and endpoint-preserving macro interpolation, but it must not reimplement the
built-in relief algorithms.

For a graded frontage, the site compiler quantizes the road-to-house-pad run to
the declared Genesis terrain horizontal scale *before* it compiles the house,
drive, path, regions, and task poses. The compiled terrain profile records both
that scale and the bounded placement adjustment. This makes every source-region
extent valid on the one site grid while keeping the recorded road and house-pad
datums, the generated geometry, and the exported materialized samples identical;
the adapter must never silently move a completed scene to make a region build.
Camera-only review is a separate non-physics materialization: it uses
`KinematicEntity` with collision disabled, whereas collision/SDF evidence must
be produced by a dedicated rigid-terrain validation run.

Height fields represent single-valued ground relief: planar and compound
slopes, camber, broad undulation, lawn micro-relief, roots, ruts, shallow
depressions, settlement, and surface transitions. Retaining walls, vertical
step/kerb faces, overhangs, undercuts, deep drains, gratings, and other
multi-valued or structural features remain explicit geometry joined to the one
height map. Unrepresentable features are rejected or declared unsupported rather
than flattened into false ramps.

Broad road and driveway finishes are semantic material regions on that same
height field, not thin box colliders placed above it. Their declared top plane
owns the corresponding terrain samples and their material raster supplies the
visual distinction. Runtime semantic mappings alias each bounded region to the
one native terrain entity, which remains the sole collision owner. Kerbs,
footpaths, thresholds, steps, retained fills, and other finishes with a real
vertical edge remain explicit geometry.

Grass has separate geometry, physics, semantics, and appearance. Genesis
`Terrain` provides the required uneven support relief through its rigid terrain
path; a surface profile carries traction, wetness, softness, sinkage/rut risk,
confidence, and policy restrictions; textures or sparse low-cost meshes provide
appearance. This does not simulate deformable turf or prove bearing capacity.
Morph defines geometry and material selects physics, but pinned Genesis does not
accept MPM/FEM materials directly on the `Terrain` morph. A genuinely
deformable profile, if required, composes the terrain profile with a supported
localized Genesis soft body or other verified multi-solver setup and must
justify its timestep/substeps, bounded solver domain, particle/grid density,
memory, coupling, and stability value against the rigid-terrain baseline; M8
implements neither competing built-in relief algorithms nor its own ground
solver. Chassis
driving, cleaning-base selection, and
stabilizer/mast authorization evaluate different conservative limits using
wheel and foot support samples, roll/pitch, clearance, terrain uncertainty, and
the configured support-polygon/stability calculation.

A scene that fails these checks is rejected before policy execution with a
stable structured reason. The generator must never silently repair an invalid
scene in a way that is absent from the recorded generation decisions.

#### 5.1.4 Determinism And Difficulty Controls

All randomness comes from an explicitly passed seed and deterministic random
source. Generation must not depend on wall-clock time, module-global random
state, filesystem ordering, Genesis entity ordering, or parallel scheduling.
The same seed and versioned inputs produce the same ordered manifest, semantic
identifiers, geometry, task definition, qualified default spawn, and complete
initial robot state within documented numerical tolerances.

Difficulty controls should be orthogonal where practical and include:

- Property topology and building arrangement.
- Neighbourhood topology, adjacent-property arrangement, street/footpath
  geometry, and density of surrounding context.
- Terrain relief, slope, cross-slope, and surface transitions.
- Signed house-to-road macro grade, house-pad elevation above the road, and
  continuous-slope versus stepped/terraced/retained frontage composition.
- Side-access width, turns, protrusions, and clearance.
- Window count, elevation, reachability, occlusion, and approach geometry.
- Vehicle location and distance to navigation, support, and mast workspaces.
- Garden, vegetation, obstacle, and clutter density.
- Garden region count, shape complexity, adjacency/connectivity graph,
  subdivision, front/side/rear distribution, structures, and multi-level
  arrangement.
- Tree count, trunk placement, canopy/branch clearance, root-area exclusion,
  and occlusion.
- Surface material and configured traction/risk semantics.
- Nominal, degraded, blocked, and exception task profiles.

These controls describe scenario difficulty rather than physical product
limits. Provisional dimensions from the PRD remain hypotheses until measured.

##### Structural Diversity Identity

The `ENV-012` synthesis corpus assigns each scene a versioned structural-
diversity signature distinct from its complete manifest digest. The complete
digest proves exact reproducibility; the structural signature proves that two
seeds are not counted as different environments merely because IDs, ordering,
paint, textures, lighting, cameras, or insignificant coordinate values differ.

The signature is computed from the compiled aggregate/region/window graphs,
quantized task-relevant geometry and elevation, surface/terrain composition,
placed object categories relative to owning regions, neighbourhood topology,
interaction roles, and task-oracle structure. It records its schema and
quantization revision. Quantization thresholds are fixed before corpus
generation, justified against robot and task geometry, and cannot be reduced
after observing collisions merely to make signatures unique.

Exactly 1,000 preregistered seeds must yield 1,000 unique structural signatures
and 1,000 valid complete manifests without retry or replacement. Every scene is
materialized, reset, stepped, and low-resolution rendered through Genesis. The
full render index is retained, while manual visual review uses the deterministic
stratified sample and extrema/outlier rules owned by the M8 delivery plan. This
corpus is separate from the `ENV-011` validation, future-qualification, and
challenge populations.

#### 5.1.5 Evidence And Acceptance

The milestone evidence contains:

- Fixed regression seeds and a broader deterministic evaluation seed set.
- Machine-readable scene manifests and validation results.
- A coverage matrix mapping every required catalog family to scene seeds and
  semantic identifiers.
- Overview and task-relevant renders assembled into human-reviewable contact
  sheets.
- Neighbourhood overview renders showing the active property, adjacent lots,
  street/footpath context, and the semantic work-region boundary.
- Genesis reset, step, observation, and render smoke results for representative
  generated sites.

Acceptance requires deterministic regeneration, complete catalog coverage,
valid geometry/topology, mixed terrain and access difficulty, coherent
reachable and unreachable task cases, and preservation of the simulator
boundary. It does not claim photorealism, production perception transfer,
detailed soil or vegetation dynamics, real cleaning quality, or sim-to-real
validation.

Acceptance also requires generated/property-based tests over the layout grammar
and a diversity report covering region counts, adjacency relationships, shape
classes, materials, elevation bands, connections, structures, vegetation, and
clutter combinations. Fixed showcase seeds alone are insufficient evidence of
layout expressiveness.

The initial real-world basis is the decomposed
[Dublin residential frontage reference set](../../research/procedural-environments/dublin-residential-frontages/README.md).
It is complemented by the decomposed
[Tralee residential frontage reference set](../../research/procedural-environments/tralee-residential-frontages/README.md),
which expands morphology, bungalow/glazed-extension, driveway, vegetation, and
overhead-utility coverage.
These sets are engineering inputs, not calibrated scene geometry. Fixed
profiles must exercise their hard topology classes without copying imagery
into simulator textures or inferring unobserved dimensions.

#### 5.1.6 Realistic Rendering Pipeline

M8 implements the [realistic rendering pipeline
requirements](../../research/procedural-environments/realistic-rendering-pipeline-requirements.md).
The pipeline uses task-recognizable low-resolution render meshes, explicit UVs,
asset-specific LOD or hierarchical context simplification, and a versioned
residential surface/texture catalog. It covers ground, facade, roof, window,
door, vegetation, vehicle, clutter, glass, metal, plastic, and weathered or
wet-looking appearances without treating visual appearance as physical truth.
Low resolution is achieved by reviewed decimation/LOD of realistic sources,
not by introducing a deliberately stylized asset family.

Rendering has deterministic `ci_fast`, `review`, and `perception_eval`
profiles. Each pins its supported renderer/backend, resolution, mesh/texture
budgets, lighting, cameras, surface features, randomization inputs, and output
channels. Advanced surface features require an explicit supported profile;
unsupported channels have recorded fallbacks rather than silently changing
appearance. Fixed-seed manifests record the complete visual selection.

Collision and render contracts remain separately declared even when one
decimated runtime mesh realizes both. Texture or normal-map detail may replace
only visual detail below the task clearance threshold. Frames, applied window
strips, steps, kerbs, deep joints, branches, and other features that affect
silhouette, occlusion, approach, cleaning topology, or collision remain
geometry. High-detail source meshes never become runtime collision; accepted
aggressively decimated runtime meshes may render and collide.

Acceptance benchmarks build, render, step, and memory cost together with mesh,
triangle, texture, and entity counts. Numeric budgets come from the fixed
representative-scene benchmark matrix and are stored in the renderer capability
manifest. M8 requires credible
visual evidence and early perception variation, but does not claim
photorealism, calibrated weather/material optics, or production sim-to-real
transfer.

Visual acceptance is per model, not only per scene portfolio. Every distinct
generated geometry or assembly family, imported render LOD/collision proxy,
terrain/structure join, and fixed reference/business scene has a registered
model digest and current visual-review record. Canonical orthographic and
perspective views include scale, wireframe/edge, normals, semantic/member IDs,
bounds, collision proxy, and applicable task overlays. The executing agent must
open and inspect the images at original detail; render success, hashes, or image
statistics cannot approve visual quality. Relevant digest changes invalidate
the review. The final fixed portfolio receives a second visual pass from a fresh
agent context or human. Exact views, defect fields, sampling rules, and pass
criteria are owned by the [M8 delivery plan](../../development/tasks/m8-implementation-tracker.md#non-negotiable-3d-evidence-contract).

Every accepted view above is a camera render of the actual three-dimensional
runtime geometry materialized through the Genesis scene path. Neutral or
diagnostic material overrides may expose edges, normals, semantics, collision,
or task truth, but the renderer may not replace runtime geometry with projected
bounds, rectangles, diagrams, SVGs, plotting output, or separately reconstructed
illustration geometry. Those outputs may remain debug aids and carry no visual-
acceptance authority. A criterion is `PASS` only when the inspected render
visibly exposes it; otherwise it is `NOT_IMPLEMENTED`, which blocks the owning
object batch, or factually `NOT_APPLICABLE`.

#### 5.1.7 Physics And Visual Materialization Tiers

The neutral scene specification assigns every object one interaction role:
`DYNAMIC_RIGID`, `STATIC_COLLIDABLE`, or `KINEMATIC_VISUAL`. This role is
simulator-neutral semantic data. The USD stage and sidecar preserve it, but only
the Genesis adapter maps it to a Genesis material/entity type; USD Physics or
prim naming alone never authorizes collision or motion.

The neutral scene also owns a conservative 3D `task_interaction_region` that
contains the stay/boundary-uncertainty volume and every normal, fault, recovery,
manual-transit, chassis, stabilizer, mast/head/tool, hose, contact, support,
collision-test, and registered sensor-physics envelope.

`KINEMATIC_VISUAL` is mandatory for every object entirely outside the task
interaction region. On the pinned
`genesis-world==1.2.2`, the adapter maps this role to
`gs.materials.Kinematic()`. The resulting `KinematicEntity` is rendered but
does not participate in physics simulation, collision detection, or constraint
solving. This follows the Genesis collaborator recommendation in [discussion
#2517](https://github.com/Genesis-Embodied-AI/genesis-world/discussions/2517)
and the merged [`gs view` kinematic migration
#2522](https://github.com/Genesis-Embodied-AI/genesis-world/pull/2522).
The role must be resolved before `Scene.build()`: loading visual context as a
fixed or collision-disabled `RigidEntity` and relabelling it afterward is not
equivalent because it still enters rigid-solver construction and kernel
compilation. The project does not rely on the deprecated `compile_kernels`
switch; upstream states that visualization still invokes kernels, while the
kinematic entity path makes the required compilation materially lighter.
The USD loader must preserve this behavior: it may enumerate or selectively
materialize stage prims through the adapter, but it cannot turn visual-only
prims into fixed rigid bodies merely because `scene.add_stage()` discovers rigid
entities. Stage/runtime parity tests assert that visual-only content has no
rigid-body, collision, contact, or constraint state. Because Genesis
`RigidEntity` subclasses `KinematicEntity`, verification must also prove that
the runtime object is not a `RigidEntity` and is owned by the kinematic solver;
a broad `isinstance(entity, KinematicEntity)` check alone is insufficient.

Classification is exhaustive. An object touching or inside the task interaction
region is `STATIC_COLLIDABLE` or `DYNAMIC_RIGID`; a boundary-spanning mesh is
partitioned or remains collidable. The one scene-wide native terrain remains the
single ground-support authority and is not duplicated to optimize context.
Neighbour ownership,
non-target status, or nominal avoidance is not enough to make reachable geometry
visual-only. The detailed construction, promotion, and evidence rules are
recorded in [Genesis visual-only context research](../../research/procedural-environments/genesis-visual-only-context.md).

External context may be static or have seeded minor kinematic visual animation,
such as tree movement or distant traffic. Its complete visual swept volume stays
outside the task interaction region and contributes no collision, contact,
support, constraint, or rigid dynamics. Animation uses simulation time and
recorded parameters. A trajectory that would touch the region is reclassified as
a collidable scenario object before it begins; expansion of the task region
promotes/rebuilds affected context before further motion is authorized.

Rendered camera visibility, collision participation, and sensor raycasting are
separate contracts. Kinematic visual entities must remain visible in required
camera renders. Genesis raycasters ignore them by default; scenarios needing
visual-context ray hits or occlusion must explicitly enable visual raycasting
and test that path. Physics and safety tests must never rely on a visual-only
entity producing contact.

The adapter should group/batch compatible static visual context where measured
to reduce entity and draw overhead, while preserving stable semantic mappings
needed by renders and evaluation. M8 records all-rigid and tiered benchmark
results for build/compile, reset/first-render, step, render, memory, and
kinematic-versus-rigid solver entity/geometry counts. The upstream source
supports a qualitative improvement,
not an unmeasured exponential guarantee; acceptance thresholds come from that
all-rigid-versus-tiered benchmark.

The local integrated-scene manual-control path deliberately composes two
representations for static collidable members before the sole scene build. One
invisible fixed USD aggregate owns collision as a single rigid body without
semantic link topology; separate collision-disabled
`KinematicEntity` visuals retain the final O1--O9 renderer's materials, UVs,
imported meshes, and visible composition. This is not duplicate collision:
only the aggregate enters the rigid solver. The native terrain and articulated
robot remain rigid, while unreachable O7--O9 context remains kinematic. The
accepted sidecar, rather than Genesis links or geometries, retains semantic
identity. `LOAD-1` maps each collidable semantic root to the shared aggregate
entity and does not promise per-object contact attribution.

The integrated development viewer also omits imported hedge/shrub foliage
shells that are geometrically buried inside their opaque foliage cores. It
retains those cores, collision proxies, interior plants, trees, and exposed
wall vines. This is a development presentation LOD only: production execution
and final visual evidence retain the complete imported foliage, and the
benchmark can force it on for an A/B against the same scene code.
prebuilt assembly records whether its scene owns a viewer, and the runtime
adapter must match that ownership before attaching the manual-control viewer
plugin. The plugin is added after build to Pyglet's active handler stack so the
focused Genesis window delivers press/release events directly, ahead of the
window-level keybinding dispatcher. The runtime queue, safety path, and
articulated actuation remain unchanged. This command is developer interaction
evidence, not M8/M9 acceptance or policy qualification; its quick-review O8
asset lock may still contain development-only fixtures.

## 6. Hardware-In-The-Loop

Hardware-in-the-loop is P2 productionization and is deferred until the Python-only autonomous reference workflow passes its policy gates. Once physical development begins, run hardware-in-the-loop tests with:

- Real robot agent.
- Real firmware or motor controller.
- Simulated camera/perception inputs.
- Simulated actuator loads.
- Simulated latency.
- Simulated faults.

This allows verification of safety gating before running high-risk physical tests.

## 7. Runtime Integration

- For the MVP, Genesis and the policy runner execute in the same Python CPU application process; they are modules of the runtime monolith, not separate microservices.
- The policy runner does not depend directly on Genesis APIs. The simulation orchestrator exchanges typed observations, action proposals, validated commands, command results, and faults between the policy, runtime safety gates, and Genesis environment.
- Genesis owns simulation reset, stepping, and simulation time. Policy code should not assume wall-clock progression.
- Genesis full observations are immutable, step-coherent snapshots. The adapter
  may reuse a snapshot until simulator or command state changes, and hot-path
  consumers should use narrow semantic reads when they need only base pose,
  mast joints, or brush compression. Every step, reset, or direct command-state
  mutation invalidates cached data; caching must never extend freshness or
  bypass measured-state, contact, stability, clearance, or fault checks.
- Use typed Python interfaces and stable semantic actuator/sensor identifiers where policy code depends on them.
- P2: consider process or network separation only when deployment constraints require it.
- P2: map stable identifiers onto the derived URDF/Xacro or MJCF model and physical firmware protocol.
- P2: expand the model manifest to include CAD revision, calibrated physical parameters, and deployment compatibility.

The initial P0 robot-description choice is recorded in [Decision 0001](../../decisions/0001-genesis-robot-description-format.md). URDF remains canonical, with Xacro reserved as a generation layer and MJCF retained as a measured fallback rather than a second hand-maintained model. [Decision 0006](../../decisions/0006-genesis-p0-robot-model-and-drive.md) defines the articulated P0 assembly, four-wheel differential drive, and coarse PBD brush that must replace the checked-in placeholders.

The original M3 adapter acceptance remains invalidated for its historical
motion evidence. R1-R4 provide the articulated robot, direct wheel-ground and
mast-controller proofs, and the bounded compliant brush. R5 now binds those
same versioned mechanisms to the simulator-neutral runtime: drive commands
persist wheel targets rather than writing the free base, mast commands block on
measured bounded servo completion rather than assigning endpoints, and the
selected brush capability mode is observable without leaking particle indexes.
Only reset and focused soft-contact rest fixtures use direct state placement.
R6 must still rerun M5 and M7 before their Genesis navigation or cleaning
results are reaccepted; R5 alone is not a qualified policy episode.

The P0 exterior geometry follows the hardware drafts where they are explicit:
approximately `750 mm x 400 mm` chassis plan dimensions, non-intersecting
side-mounted wheels, an enclosed yaw servo below an offset `200 mm`-radius
turntable, an offset mast trunnion, a visible linear-elevation actuator
depiction, two front stabilizers
deploying forward-outward at approximately `30-45 deg`, and four named camera
frames (front, rear, elevated, and cleaning head). The cleaning head spans
laterally across the facade; its cleaning face and head-mounted camera are
normal to facade-facing `+X`.

The `mast_yaw` revolute joint connects the chassis directly to
`mast_yaw_base`, representing the output axis of the enclosed servo without an
extra exterior housing or artificial plate marker. The black turntable and
every upper mast member rotate together. Dedicated yaw review poses make the
rotation inspectable through the asymmetric upper assembly. R1 assigned review
poses prove geometry and hierarchy only; R3 must still prove time-progressive
actuation in full physics.

The cleaning head uses a rigid backing/carrier in the URDF and a visibly
tufted low-polygon surface. R4 adds its separate coarse PBD elastic contact
volume after loading the rigid robot, then attaches only the volume's backing
particles to the `cleaning_head` link. This avoids thousands of individual
bristle bodies while preserving visible brush depth and bounded compliance.
The provisional `0.06 x 0.24 x 0.06 m` rigid carrier is smaller than the
`0.06 x 0.35 x 0.12 m` compliant brush volume in both facade-tangent axes, so
the rigid collision body cannot make safe pane-edge coverage impossible before
the clearance policy accounts for measured uncertainty. Its cleaning-head
carrier and camera are offset `30 mm` toward the brush's lower edge. The rigid
lower edge is flush with the compliant volume while the brush has `60 mm` of
top overhang for top-frame cleaning. The predictive rigid OBB uses the same
axial offset rather than approximating the asymmetric assembly as concentric.
The camera remains behind the brush face inside the same bounded rigid envelope
instead of protruding above the brush into the top-frame clearance.
These dimensions are simulation geometry, not a released physical
cleaning-head design.
Its PBD configuration and `soft_contact`/`visual_only` capability mode are
versioned with the robot/controller inputs.

Mounted-cleaning clearance models that compliant volume and the rigid carrier
as separate oriented swept envelopes. Glass cleaning may permit only bounded
compliant brush-edge contact with the selected window assembly; this permission
does not extend to the rigid carrier, mast, adjacent facade, another window,
vegetation, or any other protected object. The explicit top-frame phase is the
exception: its selected contact region is the window frame assembly, so the
clearance gate may accept rigid-carrier and compliant-brush contact with the
top-frame/side-frame and internal member geometry named for that frame. Full
reachable-window coverage extends that same region-scoped permission to the
reveals and the lintel, which are cleanable surfaces of the opening rather than
protected facade: the planner emits explicit frame-region strokes for them, and
only members it actually sweeps are granted contact. The permission still does
not extend to the sill, the wider facade, vegetation, the mast sweep, or any
glass stroke. The sill stays excluded because it lies below the mounted reach
floor, not because contact there would be unsafe. Residual risk is concentrated
at the lintel, which stands furthest proud of the glass and so pushes the
compliant envelope closest to the facade above the opening; the mast segments
carry no permission override and are still checked against every obstacle. The brush centreline
remains inside its assigned pane during glass boxes, and neither brush
compliance nor a pane contact id authorizes crossing a mullion, transom, frame,
or sill. Mast capsules use exact Euclidean segment-to-box distance rather than
axis-aligned box inflation, avoiding false collisions at diagonal box corners
without weakening the declared radial clearance.
The tool test likewise uses the complete oriented-box separating-axis test
rather than converting a yawed carrier back to a world-aligned box. Mast
clearance uses the elastic model's stage-specific outside radii (`25`, `22`,
`19`, `16`, and `13 mm`) plus an `8 mm` routed-hose allowance; it does not
inflate the complete tapered pole to the former uniform `70 mm` radius.

Before another Genesis build, the seed-`701` exact M8 review runs the retained
`scripts/robot/analyze_mounted_cleaning_clearance.py` analytic preflight. It checks the
initial lift, `0.25 m` facade backoff, contact acquisition, every at-most
`0.20 m` Cartesian transit step and cleaning waypoint, panel transfers, and
retraction against transformed M8 bounds. The shared
`m5-mounted-clearance-exact-m8-review-v2` profile uses millimetre-scale
measured/oracle bounds and a `3 mm` bound on flex change between feedback
samples. Both the analytic preflight and renderer receive that profile
explicitly; the renderer must not silently substitute the generic field-
localization profile. The preflight also resolves the top-frame stroke to the
M8 top rail's explicit contact line rather than the glass-box upper edge; the
line remains above the glass top while being biased below the rail's upper edge
so the brush envelope clears the facade/lintel. The measured static elastic
offset remains closed-loop Cartesian tracking error rather than being
mislabeled as scene uncertainty.
At a task-local `0.82 m` pane-front distance and `0.25 m` lateral offset it
passes all `188` interpolated steps while intentionally omitting the sill-
blocked bottom `0.286 m`, preserving exactly `80%` planned glass coverage.
This cheap result is a precondition for rendering, not Genesis dynamics,
contact, stability, wind, or cleaning-quality evidence.
That `0.286 m` is the floor for *this* standoff, not a property of the machine.
The boom must cross a sill protruding `345 mm` in front of the glass, so how low
it can cross depends on where the boom starts, and the scene therefore carries
`base_approach_m`: a signed shift of both the spawned chassis and the cleaning
mapping's mast pivot, which must move together or the commanded head and the
physical mast silently disagree. Where one standoff cannot authorize every row,
the window is cleaned from more than one parking position, with the mast stowed
across every base move; coverage is judged over the union of setups. A raised
chassis is deliberately *not* offered: no lift is specified for this robot, and
simulating one measures a machine that does not exist.

The first 2026-07-19 remote run remains failed evidence. It paused during top
backoff after a `0.063587 m` Cartesian correction because the renderer had
incorrectly retained the generic field profile, whose wider uncertainty
envelope intersected `house.window.front.left.lintel`. The recording also
exposed the PBD brush remaining at the sill while the head rose: the full M8
scene made Genesis's global link index differ from the robot-local index used
by runtime attachment. Runtime now binds particles to the global link index
and has a regression with deliberately different indices. Neither repair
accepts that recording; a new motion-backed run and human review are required.

That new run verified the brush remained attached and reached contact
acquisition, then failed safely on a `0.074391 m` correction against
`house.window.front.left.frame.top`. Replaying its exact measured, desired, and
corrected head coordinates without Genesis reproduced the collision: the
concentric `60 mm`-high carrier left only `30 mm` of compliant top overhang.
The carrier and camera are now shifted `30 mm` toward the lower brush edge,
leaving the `120 mm` brush and its cleaning trajectory unchanged. The recorded-
coordinate replay passes with the matching asymmetric rigid OBB. This is a
pre-render regression, not accepted Genesis evidence.

The next run cleared the shifted carrier and reached compressed contact, but a
second full Cartesian correction then drove against that compliance for
`10.8 s` of simulated motion and moved the physically stabilized base
`27.394 mm`, beyond the unchanged `20 mm` drift limit. The supports were
deployed; this was not repaired by weakening the drift gate or retuning joint
forces. Contact execution now separates coordinates: `2-20 mm` measured brush
compression owns facade-normal depth, while a maximum `5 mm` pane-tangential
error remains subject to IK correction. A compression-backed arrival is
accepted only after the gate rechecks measured carrier/mast clearance and base
pose. Excess compression still pauses. These checks are simulator-neutral
policy behavior and require another remote Genesis run before acceptance.

That run correctly invoked the compression gate but exposed that runtime
compression was still measured in the world frame. Translating the attached
head from the sill to the window top was therefore reported as an impossible
`0.332357 m` compression. `m3-r4-pbd-brush-v3` instead transforms exposed
particles into the measured `cleaning_head` frame and compares their local
facade-normal depth. Unit coverage translates and rotates the complete head and
brush with zero reported compression, then resolves a `10 mm` local bristle
deflection as `10 mm`. The impossible reading remains failed evidence; another
remote run is required.

The next moving-frame run reported a plausible `21.688 mm` compression, only
`1.688 mm` above the unchanged limit. The executor was still completing the
nominal contact endpoint instead of stopping on the first acceptable contact
sample. The limit remains `20 mm`; contact acquisition now subdivides the
backoff-to-pane approach at `5 mm` and terminates immediately when both
compression and tangential error are in bounds. A unit workflow regression
proves the accepted first sample is below the nominal endpoint. This change
requires another remote run; it is not a retroactive acceptance of the failed
recording.

The next exact-M8 run reached `CLEANING` and completed 11 cleaning mast
commands before failing closed at `20.586 mm`, `0.586 mm` over the unchanged
maximum. Acquisition had stopped at a valid fine-step sample, but the cleaning
path reconstructed the nominal contact pose and thereby restored the planner's
facade-normal glass-depth target. The executor now retains the facade-normal
coordinate of the first accepted compression sample throughout that panel and
changes only pane-tangent coordinates. Missing compression and sub-`2 mm`
contact during cleaning no longer fall through to geometric arrival
correction; they fail closed as invalid feedback or contact loss. This policy
repair requires a new remote run and is not acceptance of the failed recording.

Review revision v10 then failed earlier in `ACQUIRING_CONTACT`, which confirms
the prior geometric fall-through had not proved minimum compression. After six
fine approach commands, the nominal contact target still had sub-`2 mm`
compression and the flexible head was `34.169 mm` outside the measured tracking
bound, including `66.733 mm` pane-tangent error. The clearance gate reported
that error before the next command, while the workflow could schedule bounded
feedback correction only after a command result. Contact pre-authorization now
routes measured `TRACKING_ERROR` through the same at-most-three-attempt,
tangent-only correction path and its `authorize_correction` clearance check.
Normal error is still not fed back through the nominal glass plane. The v10 MP4
SHA-256 is `25f8d605b401e17f84171e1382fc092c96f8b4b2d84dd92f90f298b901beed3c`;
it remains failed evidence.

Review revision v11 then exercised the new pre-command branch but exposed a
state-machine loop. A successful tangent correction with sub-`2 mm`
compression remained pending, so the workflow replayed the same mast command
510 times and reached the 512-advance scenario ceiling in
`ACQUIRING_CONTACT`; no stroke or coverage result was emitted. The `80.11 s`
simulated episode took `2257.363 s` remotely and its MP4 SHA-256 is
`db025578d01d25030c52c6d4f331599a184dbfcb7fe6f03f8369cd69a7253fe2`.
The executor now represents command-space and desired measured-contact
coordinates separately. A completed low-compression correction clears its
pending action, persists only the tangent command offset, and lets the next
guarded normal step advance. A deterministic regression reproduces the
low-compression correction and reaches valid `10 mm` contact in the next step
instead of replaying. No further Genesis render was started for this repair.

Review revision v12 verified that correction replay was removed: acquisition
completed, water enabled, and the workflow entered `CLEANING`. After the second
cleaning mast command, compression fell to `1.771 mm`, `0.229 mm` below the
unchanged `2 mm` minimum, and the policy paused as designed. For a flexible
mast, bounded contact loss is recoverable rather than immediately terminal.
The executor now disables water, preserves the current waypoint and tangent
compensation, reacquires normal contact in `5 mm` steps, and resumes only after
measured compression and clearance pass. Two failed recovery cycles remain a
terminal contact-loss pause. The failed v12 MP4 SHA-256 is
`3bad41999c298426424d9efb563d5e2efb3895afdded6ecdc5ace7969f16ad82`.

Review revision v13 proved both water-off recovery cycles completed and resumed
the same cleaning waypoint. They nevertheless reacquired at the first sample
above `2 mm`, after which the same tangential stroke immediately fell to
`1.771 mm` and then `1.376 mm`; the two-cycle budget correctly terminated the
episode. Its failed MP4 SHA-256 is
`c345148344f461bdcf142e564bfc79ae2586b6084c4de4ec0a9b3517b767de93`.
Acquisition and recovery now target `10 mm` nominal compression, centered in
the unchanged `2-20 mm` safety band. A deterministic test proves a safe `5 mm`
sample continues to the next `5 mm` approach step and stops at `10 mm`.

Review revision v14 used the new contact margin, completed acquisition and one
loss-recovery cycle, then measured `20.204 mm` during a tangent correction,
`0.204 mm` above the unchanged maximum. It failed closed; its MP4 SHA-256 is
`86e6fb98bcd33d8426d42e135706446dd9c8c51a3240294cc577927e04514d0f`.
Review revision v15 exhausted that four-step release budget: after water-off
backoff of `20 mm`, compliant-brush compression still had not relaxed to the
`10 mm` target. Its failed MP4 SHA-256 is
`9e7d1a5b6e7c72990432b7405d99cc02c3a4f91faa71e3ffd29f05ab56ba31f8`.
Contact control therefore distinguishes a soft `5-15 mm` regulation band from
the unchanged hard `2-20 mm` acceptance band. Contact motion is subdivided at
`50 mm`, outside-soft-band samples disable water and return toward `10 mm`, and
normal release is bounded to twelve clearance-checked `5 mm` steps (`60 mm`).
A hard-limit sample remains terminal and cannot become valid evidence merely
because a later command relaxes the brush.

Review revision v16 validated the preventive regulator with a `16.066 mm`
sampled maximum, first-panel completion, and a guarded panel transition. It
then stopped at the second panel because `9.276 mm` at the geometric contact
target did not equal the nominal `10 mm` setpoint. The failed MP4 SHA-256 is
`8a0e9b0cfa009f86b86038a07435b8639e8934f79ad8279999eca216985036bd`.
The nominal target therefore carries a `1 mm` arrival tolerance that represents
compliant solver and sensor resolution; neither the `5-15 mm` regulation band
nor the `2-20 mm` hard band changes.

Review revision v17 triggered release at `15.366 mm`, then exposed an incorrect
controller target: continuing toward the `10 mm` midpoint drove an underdamped
`14.404-16.873 mm` oscillation across all twelve backoff steps. Its failed MP4
SHA-256 is
`aeeca5cf268c7f6f0b63fde8f46371e54e8ca6068a77a171194803b97e8b0047`.
The high-side controller now applies band hysteresis: trigger above `15 mm` and
resume on the first sample at or below `15 mm`. The midpoint remains the
acquisition/low-side target and is not an overpressure-release acceptance gate.

Review v18 resumed at `14.790 mm`, immediately returned to `15.144 mm`, and
plateaued at `15.593-17.719 mm` during release. Review v19 added `0.5 s` holds
and instead measured a stable `18.386 mm` plateau. Their failed MP4 SHA-256
values are `a03138f623e891aa2d9a8672d069811173770a6db35492dc4e402a91b3038ff0`
and `bde0a4a4a58f75aaf14ff9dec9ccf5a6a40f92a2dd7983584eaecfe5d79b8648`.
The experimental timed-hold command extension was removed. High-side reset now
reuses the simulator-neutral guarded mast-position path: full `80 mm` backoff
in `5 mm` steps, then same-waypoint reacquisition. No Genesis API or direct
simulation stepping enters policy.
Review v20 kept compression at or below `15.366 mm` but reached its
twenty-command interpolation/correction limit before measured full-backoff
arrival. Its failed MP4 SHA-256 is
`50e6f52bac8548cb32d00d3b36e73686bd32a6de9045b24b1a57f4166af0ec95`.
The command guard is now 32; the Cartesian target remains exactly `80 mm` away,
so additional allowance covers feedback correction rather than extra travel.

The residential full-window scene separately requires `250 mm` of non-contact
backoff to clear projecting frame geometry during initial alignment and panel
transit. That structural-clearance distance must not replace the `80 mm`
water-off pressure-reset target: a `250 mm` reset requires at least fifty
`5 mm` commands and deterministically exceeds the 32-command recovery guard.
The window target provider therefore publishes the two distances as separate
contracts.

The direct R2 drivetrain uses the physical `0.10 m` wheel radius and `0.55 m`
left/right ground-contact centre spacing in the declared differential-drive
conversion. Its provisional nearly square support layout has a `0.42 m`
wheelbase. `m3-r2-wheel-v2` applies a `10 rad/s²` wheel-target ramp, `20`
Genesis velocity gain, `35 N*m` torque bound, and `0.10` wheel/ground friction
at a `0.01 s` step. These are versioned P0 simulation estimates, not calibrated
tyre, motor, or terrain parameters. R5 must reuse this version rather than tune
a second runtime drivetrain.

Residential O5/M9 rigid resets scope a `125` velocity gain to the parked mast
assembly while preserving the R2 wheel gains. That reset-specific damping is
shared by qualification and loading; it is not a second drive calibration and
does not alter the admitted pose or write state after reset.

Missing detailed drawings do not justify omitting the robot assembly. R1 uses
labelled P0 estimates to provide visible, articulated stabilizer arms/feet,
nested mast stages, mounts, housings, and conservative collision geometry while
preserving the known envelope and attachment relationships. This geometry is
adequate for software interaction and visual review, not a claim about final
linkage, swept volume, support load, manufacture, or CAD parity. Drawing-backed
mechanics and calibrated mass/load behavior remain required before physical
stability claims. The elevated camera is an off-centre retractable assembly
with a visible housing, inner mast, camera, and prismatic joint.

Each provisional stabilizer uses a `0.10 m` moving carriage on a `0.30 m`
prismatic travel axis. Carriage length and actuator travel are intentionally
separate: equating them made the retracted rear end protrude through the
turntable even though the hardware requirement keeps the support inside the
chassis envelope. R3 still owns deployed contact placement, swept clearance,
load behavior, and time-progressive controller evidence.

URDF is a tree and cannot directly represent the closed kinematic loop formed
by the yaw plate, mast trunnion, mast, and two-ended linear actuator. Genesis
therefore uses `mast_elevation` as the independent revolute simulation
coordinate. The actuator body/rod depiction must remain visually coherent
across the R3 review poses, but does not supply a calibrated
stroke-to-angle or force mapping. A later mechanism model must provide those
relationships before physical-readiness claims.

R3 consequently keeps the two actuator pieces visual-only: giving the open
depiction independent collision boxes creates a false body/boom contact rather
than the unavailable closed linkage. The mast yaw plate, trunnion, boom,
telescopic stages, head, camera pole, stabilizer legs, and feet retain active
collision shapes. Their conservative proxies include explicit pivot and
nested-stage clearance. The first stage begins `0.05 m` above the elevation
pivot and its inset collision proxy stops short of the trunnion; combined with
the `1.45 m` head offset and four `1.25 m` travels, this represents `1.50 m`
contracted and `6.50 m` fully extended reach without a false trunnion contact.

The direct R3 controller owns one semantic coordinate per yaw, elevation,
extension, and paired stabilizer group. It uses persistent Genesis PD position
targets with versioned velocity ramps, stiffness, damping, URDF force ceilings,
completion tolerances, residual-speed bounds, hard-limit target margins,
timeouts, and measured holds. Under
[Decision 0012](../../decisions/0012-coupled-telescope-and-measured-tool-pose.md),
the first extension joint is the only powered telescope coordinate. Three URDF
mimic constraints make the remaining visible stages equal-travel followers.
All four stage positions are observed, summed into semantic extension, and
checked against their limits, but followers never receive independent gains,
force ranges, or position commands. This is a coordinated P0 abstraction and
does not select the eventual pneumatic or internal-cable transmission. Runtime
and policy code do not import the direct evaluator. R5 reuses its accepted
parameters inside the Genesis adapter and exposes only simulator-neutral
commands, measured results, faults, and observations.

The R5 adapter selects controller configuration by physical activity. Mobility
uses `m3-r2-wheel-v2` wheel targets and parked-assembly hold gains; mast work
uses `m3-r3-articulation-v5` position gains, force ceilings, target rates,
tolerances, and timeouts. A measured mobility-hold check prevents wheel targets
while the mast, supports, or elevated camera remain outside the accepted parked
pose. A mobility-return mast request contracts first, restores elevation/yaw,
then retracts both supports. Stop, pause, watchdog, fault, and E-stop all reach
the same adapter halt primitive: wheel targets become zero and articulated
targets become the current measured pose.

`visual_only` does not instantiate PBD solver options or particles.
`soft_contact` creates the one accepted coarse elastic brush and internally
attaches its backing particles. The public observation carries capability mode,
brush revision, and aggregate compression only; PBD particle identities and
Genesis-local indexes do not cross the adapter boundary.

Mass provenance is explicit and preliminary. The chassis uses the documented `10 kg` dry target, the two telescopic stages split the documented nominal `5 kg` powered-mast case provisionally, and the cleaning-head backing plus PBD brush use the conservative `500 g` brush-only assumption until component data exist. The yaw plate, trunnion, and stabilizer masses are primitive-model estimates. Wheels, linear-actuator visuals, cameras, camera mounts, fittings, hose, water, and several drive components do not yet have measured inertials. Therefore this fixed URDF plus attached brush entity is sufficient for software integration and contact smoke tests, but not for a real stability, brush-force, or actuator-load claim; the documented `1.5 kg`, `5 kg`, and `8 kg` mast cases require a parameterized mass model once measured stage/BOM data exist.

R3E separately selects the passive reduced-beam mechanics in
[Decision 0009](../../decisions/0009-genesis-elastic-mast-representation.md).
At nominal `0.25 m` spacing, orthogonal passive Genesis joints carry stiffness
from overlap-aware tube `EI` and damping from downstream represented inertia.
The visible cylinders and rigid head are collision-bearing members of the same
mechanical chain. The simulator-neutral boundary exposes the measured
`cleaning_head` world pose and velocity after elastic dynamics, aggregate head
displacement, maximum reduced curvature, residual speed, finite state, and
named excessive-deflection, invalid-mechanics, and non-recovery faults; it does
not expose Genesis joint indexes. A configured pose-error bound accompanies the
measurement; target, base-localization, facade, obstacle, and wind uncertainty
remain separate inputs that downstream clearance authorization must add
conservatively. R3E direct evidence is not yet the R5 runtime robot:
R5E owns combining the elastic reduction, telescope articulation, and R4
brush before R6 consumes the resulting mechanism.

Milestone 4 keeps that parameterized mass model outside the URDF in a versioned
feasibility configuration. Its deterministic support-edge moment evaluator
accepts explicit scenario support geometry, tank fill, slope, wind profiles,
freshness, uncertainty, and mast cases. `p0-feasibility-v2` declares that
`elevation_rad` is the articulated joint's tilt from vertical (`0` upright),
matching URDF, inverse kinematics, and wind-load transformation. Historical v1
parameters retain their explicit ground-plane reference and are not silently
reinterpreted. The same simulation-time wind profile can drive both M4's
overturning calculation and the Genesis elastic-mast load; the latter rotates
robot-frame ground-plane force into the current yaw/tilt mast frame before
applying generalized bend loads. The model is suitable for P0 policy rejection
and scenario comparison, but must not be used as a physical validation claim
until the crane-leg linkage, contact geometry, component masses, projected
area/drag, and load data are drawing-backed and calibrated.

`src/robot_cleaner/simulation/genesis/` is the explicit production Genesis boundary. Third-party Genesis API imports, Genesis-local indexes, backend initialization, scene ownership, and simulator-owned assets exist inside that package and stop at its adapter leaf modules. Shared contracts, neutral scene models, runtime, and policy remain simulator-neutral. Procedural residential construction lives under `simulation.environment.residential`, while the declarative 3D representation it produces lives under `scene`; this keeps simulation as one execution route alongside a future real-world deployment. The always-on general suite statically rejects invalid cross-layer imports and any direct third-party Genesis import outside the boundary.

The solver device is selected explicitly by the `GENESIS_COMPUTE_BACKEND` environment variable, which accepts `cpu` (the default) or `gpu` and rejects any other value at initialization. Autodetection is deliberately not used: solver kernels are only deterministic within one device, so a run that silently adopted whichever accelerator happened to be present would make its recorded evidence incomparable with CI and developer laptops. The chosen device is logged with both `simulation.genesis_initialized` and `simulation.environment_ready` so every run's evidence names the hardware that produced it. CPU remains the default and the only backend exercised by ordinary CI; GPU is an opt-in for hosts rented to shorten long qualification renders, and results from the two backends must not be compared numerically.

Water supply remains a boolean, but the **nozzle reaction thrust is modelled**. `WaterSetCommand` carries `flow_rate_l_min` and `nozzle_area_mm2` alongside `enabled`, because a boolean alone cannot yield a magnitude; the reaction follows `F = rho * Q^2 / A`, spanning `0.09 N` at `1 L/min` through a `2 mm` orifice to `0.8 N` at `6 L/min` through `4 mm`, with the command defaults (`3 L/min`, `7.07 mm^2`) sizing the mid-envelope `0.35 N` that autonomous cleaning currently commands. No fluid simulation is involved: while water flows, `GenesisRuntimeMechanisms.prepare_step` applies a constant external force at the `cleaning_head` link along the local `-X` spray axis — the direction that pushes the robot off the glass — re-applied every step because the rigid solver clears external forces per step. Rejected water commands, halts, elastic-mast faults, and reset all clear the thrust, so it never outlives the flow that produced it.

Modelling this matters for the `20 mm` base-drift bound rather than the `200 N` extension force limit, against which the thrust is noise. Unlike the brush contact reaction, it is sustained and directional, loading the same drift budget in the same direction for a whole stroke — and that budget has been tripped by as little as `7 micrometres`. Base-drift and tilt evidence recorded before this force existed therefore understates the load the real machine carries and should not be compared numerically with evidence recorded after it. Because the reaction is sub-newton against a stiff mast, its effect on head position is smaller than `float32` position quantization, so the Genesis-tier test asserts on the solver call itself — magnitude, link, and local axis — rather than on observed displacement, which at this scale would measure numerical noise instead of physics.

**The base-drift verdict under this thrust is unverified.** No M5 review render has been completed since the force was added, so it is not known whether seed `701` still passes the `20 mm` bound with the reaction applied. Closing the modelling gap is not the same as re-validating the bound, and a passing pre-thrust drift figure must not be cited as evidence that the bound holds under load. The expectation — untested — is that the effect is small, because measured drift accrues during mast-extended panel transits rather than during cleaning, and water is off during transits; the thrust therefore loads the phase that was already well-behaved. That reasoning is a prediction, not a result. Anyone re-running `render-m5-residential-cleaning --seed 701` to settle it should expect roughly two hours on a CPU-only host and is better served by a rented GPU box.

The Genesis adapter uses the repository `structlog` pipeline for low-frequency operational boundaries such as initialization, environment reset/close, and typed simulator command rejection. Deterministic runtime events remain owned by the runtime event log and are mirrored through the same pipeline. Per-step observations and commands are not logged directly by the adapter because they are high-rate state, not application lifecycle records.

The integrated manual viewer is presentation, not a simulation-time owner.
Physics remains at 100 Hz while an integer tick scheduler publishes visual
state at 30 Hz; keyboard press and release edges reach the control queue from
the viewer thread independently of that publication cadence. The Linux
interactive recipes select the measured GLX backend before Python imports
Genesis, while explicit caller overrides and headless EGL workflows remain
unchanged. Immutable collision-disabled scene geometry with identical resolved
appearance may share one kinematic render entity. Every member retains its
semantic ID and a stable triangle-range runtime locator, and collision roles,
dynamic entities, and imported meshes with embedded materials remain separate.

Genesis execution profiles also separate required solver/controller work from
the simulator-only elastic-mast oracle. The default `development` profile keeps
physics and controller target preparation at 100 Hz but transfers and reduces
exact elastic state at 10 Hz, bounding a new diagnostic condition to 0.1
simulated seconds. Reset settlement remains full-rate. Accepted runtime,
qualification, and elastic-evidence entrypoints must select the explicit
`production` profile, which samples on every physics tick. Neither profile
makes application safety depend on exact Genesis state; this channel remains a
simulation diagnostic and qualification monitor.

Per-stage timers are disabled during ordinary stepping. An explicit benchmark
interval may collect mechanism preparation, viewer scheduling, Genesis step,
bookkeeping, safety scheduling, mechanism-state transfer, and elastic
reconciliation distributions. Reports separate aggregate Genesis-step time
from all non-Genesis loop work and record broad observation cost outside the
measured interval.

### 7.1 Milestone 3 CI Strategy

Tests are divided by expensive runtime boundary:

- `tests/general/` owns deterministic tests that do not import or initialize Genesis and runs in the always-on Python quality job.
- `tests/genesis/` owns tests of `src/robot_cleaner/simulation/genesis/` and the public adapter behavior. Its CI job runs with `PYOPENGL_PLATFORM=egl`, `show_viewer=False`, xdist disabled, and one process-scoped scene atlas.
- `tests/rendering/` owns camera and visual-regression assertions, but participates in that same Genesis pytest process and scene atlas. It is not a second scene-building job.

Selected tests declare one or more stable `genesis_case` slot IDs. Collection registers only those slots, freezes the catalog before fixture setup, translates each slot into a unique internal-name and local-to-world frame with guard-band separation, and then performs exactly one `genesis.init()`, one `genesis.Scene(...)`, one `Scene.build()`, and one final scene teardown. The catalog owns an append-only slot order so a slot keeps the same guarded world frame in affected and full selections. Each test lease resets the master scene, deterministically reseeds Genesis, clears adapter-owned runtime state, and exposes its slot-relative entities and cameras. Ordinary render/materialization slots move from their guarded build frame into the precise local execution frame only while selected; state-write-sensitive dynamics slots stay fixed in their guarded frame and translate observations back to local coordinates. R2 wheel and R3 articulation cases share one fixed canonical-robot slot and reconfigure their own controller gains after reset. Repeated legacy render passes replay the same prebuilt handles; shaded, segmentation, normal, edge, bounds, and collision diagnostics do not require another build. CI budgets fail immediately on a second initialization, scene construction, or build, and session completion asserts all four lifecycle counters.

After the independently bounded atlas build completes, fixture setup performs
one discarded shaded/semantic/normal camera render to compile the process-shared
CPU rasterizer before function-only test deadlines begin. Test bodies still
render and validate every required camera output; the warm-up changes neither
their pixels nor the 30-second function budget.

Atlas registration also enforces the physics-participation boundary by design:
render/materialization slots explicitly disable collision, including on native
terrain, unless a selected ordinary test names a contact, support, dynamics,
traversal, or collision-parity assertion. Kinematic material alone is not an
accepted performance control. Collision-enabled entities in the shared atlas
must be the minimal set required by those selected physical assertions; visual
collision-role overlays do not justify SDF or contact preprocessing.

Robot cases contribute an explicit `visual` or `rigid` capability to one
canonical robot slot before registration freezes. The selected capability is
the union of the collected cases: a render-only affected run materializes the
URDF once as a collision-disabled kinematic entity, while any wheel, mast,
support, contact, or rigid-state assertion upgrades that same slot to the one
articulated rigid entity for the process. Rendering then reuses the rigid
superset; the atlas never builds both robot representations. R2/R3 evaluators,
the runtime adapter, and the single-pane scenario bind by stable entity names
to that same robot and ground. The pane remains a non-colliding kinematic
attachment until a selected test makes a physical pane-contact claim. This is
a scene capability contract rather than a hidden CI mode, so local affected
runs and CI use the same construction path.

The ordinary atlas lets Genesis merge fixed robot links except for the cleaning
head, four sensor frames, and two stabilizer feet that runtime addresses by
stable semantic name. Merging retains source URDF geometry, collision shapes,
inertia, movable joints, and rendering while removing solver-only fixed-joint
topology. Qualification and standalone robot evidence keep every authored link
independent so link-level inspection remains against the complete source model.

The atlas treats accepted source geometry, its CI proxy, and derived solver
acceleration data as separate contracts. Exact O1 qualification and evidence
retain the complete 193-by-193, 0.25-metre compiled heightfield used by terrain
ownership and support queries. Ordinary CI preserves that field's endpoints
and world extent but samples it to a 16-by-16 watertight rigid mesh before the
Genesis entity is created, then fixes the auxiliary SDF lattice at 16 cubed.
Using a generic mesh avoids compiling Genesis's specialized native-terrain
contact kernels for a proxy while preserving every selected height. The ordinary tests
therefore prove scene lifecycle, semantic binding, coarse collision
participation, and render plumbing; they do not prove exact-resolution terrain
contact or visual fidelity. Qualification and evidence commands do not set the
CI grid limit and continue to use every accepted sample. CI manifests and
reports must identify the proxy so it cannot be mistaken for qualification
evidence.

The canonical rigid robot and dedicated asset or structure collision evidence
retain their authoritative URDF links and meshes while ordinary CI explicitly
selects a measured 32-cubed auxiliary SDF ceiling instead of inheriting
Genesis's 128-cubed default. This is an acceleration-structure setting, not a
claim that a visual entity is physical or that coarse source geometry is
acceptable. O2 ordinary CI additionally binds a manifest-labelled representative
semantic subset spanning the main volume, foundation, rotated roof boxes, gable
mesh, rectangular pane, and triangular pane. This proves primitive and mesh
collision-role plumbing without contributing every fixed structural collider to
the shared solver; non-CI qualification and evidence retain the complete accepted
O2 source geometry. Blueprint
preparation also content-reuses deterministic immutable scene specifications
within the pytest process. Review and collision slots with the same seed,
profile, grade, and generator revision therefore share one materialized terrain
and object specification before contributing their distinct entity roles to
the sole scene.

The time-bounded ordinary CPU atlas selects Genesis's conjugate-gradient rigid
constraint solver and stable GJK collision path. Its accepted cases assert the
same observable contacts, joint limits, articulation motion, support deployment,
and runtime state as the defaults, while avoiding the Newton solver's cold
sparse-Cholesky and mesh-SDF kernel families. This is an ordinary-CI execution
proxy only: qualification, evidence, and standalone production simulation retain
Genesis's default Newton and collision configuration and must satisfy their own
measured physics gates.

The dependency-free `scripts/development/check_genesis_lifecycle.py` gate runs immediately after checkout, before change detection. It statically requires the sole initialization, scene-construction, and scene-build call sites to remain in the lifecycle owner; rejects direct or dynamic lifecycle escapes elsewhere; and rejects project or third-party Genesis imports, dynamic imports, and Genesis markers under `tests/general/`. Moving a compatible test to explicit qualification is not a performance workaround. The only current exclusions are the cold/warm P2 construction benchmark and the O8 raw referenced-USD construction assertion, because their observable requirement is independent scene construction itself. They remain executable through `just test-genesis-qualification` outside ordinary PR CI.

The existing PNG-size and blue-pixel assertion is only a render-path smoke test. It cannot accept the robot model. R1 adds canonical actual-Genesis views, known scale, semantic and active-collision overlays, articulation poses, concrete visual observations, and an independent review. R2-R4 add rendered motion/contact sequences. None claims photorealism, detailed CAD parity, or cleaning-scene fidelity.

`just ci` remains the complete local reproduction command and runs all implemented tiers. CI runs general for code changes, then conditionally runs environment generation for owned scene and shared-contract paths in parallel with conditional Genesis. The fixed-seed adapter integration validates model loading, semantic identifiers, reset, stepping, simulation time, state/contact/limit mapping, typed failure mapping, and runtime-controller dispatch without requiring a display or GPU.

The Genesis CPU job uses dedicated `GS_CACHE_FILE_PATH` and `QD_OFFLINE_CACHE_FILE_PATH` directories so it can retain Genesis's content-addressed preprocessing (including rigid-geometry SDF artifacts) and Quadrants offline kernel artifacts separately from a developer's cache. These disk caches do not contain a live built scene: the atlas remains a process-local object assembled and built once per selected pytest invocation. Quadrants offline caching is explicitly enabled without automatic cleanup. Each run reports both restored cache sizes, restores the latest compatible snapshot by prefix, runs the gate, then writes a new immutable snapshot under a run-specific key; this rolling pattern is required because GitHub Actions caches cannot be updated in place. The cache prefix includes pinned dependencies, Genesis and OpenUSD inputs, the atlas catalog, rendering tests, and lifecycle enforcement. Before a new snapshot is saved, CI bounds the Genesis scene cache at `2 GiB`; evicted derived artifacts are safely regenerated later. General test phases use a 30-second pytest timeout. Ordinary Genesis test functions use the same 30-second limit with fixture timing excluded, while lifecycle ownership wraps the sole atlas initialization, assembly, and build in an independent 180-second signal deadline. Qualification owns separate measured limits. Every CI pytest recipe uses `--durations=0 --durations-min=60.0`, so each setup, call, or teardown phase over one minute is visible without failing the run. Interactive viewers, photorealistic rendering, accelerator backends, large parallel environments, and performance evaluations are excluded from the normal PR gate.

## 8. Acceptance Criteria

### P0/P1 Robotics Policy

- Genesis completes a representative end-to-end autonomous job under human supervision without routine human driving, target selection, alignment confirmation, or per-pane completion confirmation.
- Genesis simulation can replay representative scenarios with realistic latency settings.
- The instantiated robot satisfies `ROB-001` through `ROB-006`: its complete
  articulated visual/collision assembly is inspectable, independently reviewed,
  and visibly coherent through its accepted motion sequences; its cleaning head
  has an accepted coarse compliant brush rather than a rigid placeholder.
- Forward/reverse travel, left/right chassis turning, stopping, and mast
  yaw/elevation/extension are measured from the instantiated Genesis robot and
  meet preregistered command-tracking, attitude/support, contact/collision,
  limit, and deterministic-replay tolerances.
- Fake localization updates, command/result plumbing, direct free-base motion
  injection without the claimed contact model, and direct mast joint endpoint
  assignment do not satisfy end-to-end movement acceptance.
- A `visual_only` brush mode may reduce drive/navigation cost, but cannot supply
  brush-contact, pane-cleaning execution, or end-to-end cleaning evidence.
- The accepted M5 and M7 scenarios use the qualified M3 controller and reconcile
  policy progress with Genesis body/joint motion and physical outcomes.

### P2 Transfer Productionization

- Simulation/HIL runs use the same command/state semantics and stable actuator/frame identifiers as the physical robot software, and reject an incompatible dynamics-model manifest rather than silently remapping it.
- Before physical autonomy is considered transfer-ready, representative hardware measurements satisfy the documented simulation prediction intervals and reality-gap tolerances for the safety- and task-critical metrics in Section 2.
- A failed transfer comparison produces a parameter/model update and regression rerun; it does not permit an unexplained physical-only behavior branch in policy or safety logic.

## 9. Open Questions

1. Which Genesis scenarios should block field trials if they fail?
2. What simulation scope should be explicitly excluded from early Genesis work, such as detailed water flow, dirt removal, streaking, or photorealistic cleaning quality?
3. Which Genesis tests are required for stability, stabilizer leg collision, latency, pole swept volume, protected-object avoidance, and failure recovery before physical field trials?
4. Which lateral-wind and gust scenarios, parameter ranges, sensor faults, and recovery outcomes are mandatory field-trial blockers for each mast extension/support envelope?
5. Should the canonical Genesis dynamics model use URDF/Xacro or MJCF after comparing import fidelity, primitive collision behavior, joint/actuator support, contact stability, tooling, and maintainability on the pinned Genesis version?
6. Which CAD-to-dynamics parameters can be exported automatically, which require measured overrides, and what tolerances should fail the model-parity checks?
7. Which robot-description fields and identifiers are generated from CAD/model configuration, and which are owned by firmware or calibrated from the physical prototype?
8. What prediction intervals and maximum sim-to-real error are acceptable for each transfer metric before physical autonomy testing may proceed?
9. Which perception tasks require photorealistic rendering or real-image augmentation rather than geometry- and dynamics-focused simulation?
