# Genesis Visual-Only Context Research

Status: Verified against the pinned `genesis-world==1.2.2` Added: 2026-07-12
Applies to:
[P0 procedural residential environments](../../software/implementation-plan.md#milestone-8-procedural-residential-environment-generation)

## Source

The project owner identified
[Genesis discussion #2517](https://github.com/Genesis-Embodied-AI/genesis-world/discussions/2517).
In that discussion, a Genesis collaborator explains that visualization still
invokes kernels and compilation cannot be eliminated, but recommends
`KinematicEntity` (`Avatar`) instead of `RigidEntity` for visualization-only
content because it compiles much faster. The linked
[Genesis PR #2522](https://github.com/Genesis-Embodied-AI/genesis-world/pull/2522)
migrated `gs view` to kinematic entities to reduce compile time and was merged
on 2026-03-10.

The installed pinned package exposes `gs.materials.Kinematic`. Its material
contract states that kinematic entities are rendered but do not participate in
physics simulation, collision detection, or constraint solving. It also states
that raycaster sensors ignore them by default unless
`use_visual_raycasting=True` includes their visual mesh in the raycaster BVH.
In pinned 1.2.2 this material routes entity creation through `KinematicSolver`
and returns `KinematicEntity`; it does not merely disable collision on a
`RigidEntity`.

## Terminology

Use **visual-only kinematic context** or `KINEMATIC_VISUAL`, not
“non-intersectable,” in implementation contracts. “Non-intersectable” can be
misread as geometry that prevents intersection. The intended object is visible
but non-collidable and absent from rigid-body contact/constraint computation.

The **task interaction region** is the conservative simulator-neutral 3D union
of the active stay region and every normal, uncertainty, fault, recovery,
manual-transit, chassis, stabilizer, mast/head/tool, hose, contact, support,
collision-test, and registered sensor-physics envelope. It deliberately exceeds
the nominal planned route. Every physical outcome M8 intends to evaluate must be
contained inside this region.

## Materialization Roles

The neutral scene specification assigns every object one explicit interaction
role:

- `DYNAMIC_RIGID`: robot or movable task object whose dynamics/contact matter.
- `STATIC_COLLIDABLE`: terrain, facade, boundary, obstacle, protected object,
  or other static geometry that the robot could contact or whose collision is
  required by a scenario.
- `KINEMATIC_VISUAL`: external context entirely outside the task interaction
  region that must render but is never used as physics evidence.

These names describe the neutral contract. The Genesis adapter maps
`KINEMATIC_VISUAL` to `gs.materials.Kinematic()` when the pinned version and
selected morph support it. The mapping happens before scene build and must
produce an actual kinematic-solver-owned `KinematicEntity`. A fixed or
collision-disabled `RigidEntity` is rejected even if it renders identically,
because it retains the rigid construction/compilation cost this role exists to
avoid. Genesis `RigidEntity` subclasses `KinematicEntity`, so runtime validation
must additionally assert that the entity is not a `RigidEntity`; a broad
`isinstance(..., KinematicEntity)` assertion is insufficient.

## Task-Region Classification Rule

The compiler constructs the task interaction region from:

- The semantic `stay_region` plus boundary/uncertainty buffer.
- Every declared chassis route and clearance envelope.
- Stabilizer deployment, preload, and failure/retraction swept volumes.
- Mast, cleaning-head, hose, and tool swept volumes over allowed and recovery
  poses.
- Fault-stop, controlled-recovery, reversing, and local manual-transit envelopes
  represented by the scenario.
- Contact, force, support, stability, collision, protected-object, and
  raycast-sensor tests that require physical/collision geometry.

Classification is then exhaustive:

- Geometry entirely outside the task interaction region must be
  `KINEMATIC_VISUAL`. It has no rigid collision/contact/constraint state.
- Geometry touching, crossing, or contained by the task interaction region must
  be `STATIC_COLLIDABLE` or `DYNAMIC_RIGID` according to its scenario behavior.
- A large mesh or terrain patch spanning both sides must be partitioned at a
  conservative boundary or remain collidable as a whole. The adapter may not
  discard collision for the inside portion merely because the owning semantic
  object is mostly external context.

This means farther houses, roofs, vegetation, vehicles, road/street context,
skyline, and neighbourhood dressing outside the region are always visual-only,
not optional rigid bodies. Conversely, property walls, gates, parked vehicles,
trees, poles, or clutter remain collidable whenever any normal or failure motion
can reach them. Being outside the nominal route, non-target, or neighbour-owned
does not prove that geometry is outside the task interaction region.

Their neutral semantic geometry remains available to rendering, ground-truth
evaluation, and boundary/perception datasets, but runtime physics never relies
on contact with external visual context.

## Static And Minor Visual Motion

External context may be visually static or use deterministic minor kinematic
animation: seeded tree/hedge movement, a distant vehicle trajectory, light or
material variation, or similar neighbourhood motion. This animation:

- is driven by simulation time and recorded parameters, never wall-clock time;
- uses kinematic transforms, renderer animation, or material variation rather
  than rigid-body dynamics;
- remains entirely outside the task interaction region for its full trajectory;
- creates no collision, contact, support, or constraint evidence; and
- preserves stable semantic IDs and deterministic camera/perception truth.

If an animated object's swept visual trajectory would touch the task interaction
region, it is not external visual motion. It becomes a task scenario object and
must be materialized collidably before the trajectory begins. If the task region
expands during replanning, affected visual context is promoted/rebuilt before
any new motion is authorized.

## Decimated Runtime Collision

Avoidance intent does not justify removing collision. A policy can fail, and M8
must observe contacts, falls, entrapment, and protected-property strikes rather
than allow the robot to pass through an object it should have avoided.

The rules for imported assets are:

- `KINEMATIC_VISUAL`: render the selected distant decimated LOD through a
  kinematic visual entity and create no collision shape, rigid contact, or
  constraint state. This is allowed only after the full conservative envelope
  proof above.
- `STATIC_COLLIDABLE`: load an aggressively decimated runtime GLB that both
  renders and collides. This is the default for cars, bicycles, trees, bins,
  furniture, tools, and clutter anywhere normal, fault, or recovery motion could
  reach.
- `DYNAMIC_RIGID`: likewise uses a decimated rendered-and-collidable runtime
  mesh when its motion/contact dynamics are an explicit scenario requirement.
- `proxy`: an optional exception for a collidable role when the decimated
  runtime mesh still exceeds a measured collision budget or behaves unreliably.
  The visible GLB remains and collision moves to a separately reviewed
  conservative primitive/convex proxy.

The source mesh is never loaded by Genesis. Decimation removes mirrors, wheel-
well detail, bicycle spokes/chains/pedals, foliage triangles, handles, and other
contact detail that the avoidance policy does not need. The remaining runtime
mesh still forms a meaningful obstacle and is visually recognizable. Diagnostic
overlays show whether `runtime_mesh`, `proxy`, or `none` supplies collision.

## Raycasting And Perception

Rendered camera visibility and physics collision are separate concerns.
Visual-only context should appear in rasterized/ray-traced camera outputs. If a
scenario uses Genesis raycaster sensors and needs those objects to occlude or
return hits, the adapter must deliberately enable visual raycasting and test
the resulting BVH behavior. Otherwise, the evaluation must not assume a
`KINEMATIC_VISUAL` object participates in collision-ray queries.

## Performance Evidence

The upstream discussion supports a qualitative compile-time improvement, not
an “exponential” numeric guarantee. M8 must benchmark representative generated
neighbourhoods against an all-rigid baseline and record:

- Scene construction/build/compile time, cold and warm where reproducible.
- First reset/render latency.
- Per-step simulation time for equivalent task-interaction geometry.
- Render time for required camera views.
- Peak memory where practical.
- Rigid/collidable and visual-only entity/mesh/triangle counts.

Acceptance requires a material reduction in physics/build cost without changing
task-relevant contacts, collision outcomes, semantic identifiers, camera
evidence, or deterministic manifests. Numeric thresholds should be derived from
the specified all-rigid-versus-tiered representative-scene benchmark rather
than invented in this planning document.

The project must not use the deprecated `compile_kernels` option as an escape
hatch. Discussion #2517 states that rendering still invokes kernels; the
supported optimization is to keep visual-only context out of the rigid solver
by materializing it as kinematic entities. Benchmarks therefore record both
kinematic and rigid solver counts in addition to wall-clock build/compile time.

## Implementation Checklist

- [ ] Add the neutral interaction-role enum and require it for every generated
  object.
- [ ] Implement the conservative interaction-envelope classifier with stable
  promotion/rejection reasons.
- [ ] Materialize the conservative 3D task interaction region and prove every
  physical scenario/query envelope is contained by it.
- [ ] Require all geometry entirely outside the task interaction region to be
  `KINEMATIC_VISUAL`; partition boundary-spanning geometry or retain collision.
- [ ] Map `KINEMATIC_VISUAL` to `gs.materials.Kinematic()` inside the Genesis
  adapter only, before `Scene.build()`, and prove the runtime entity is
  kinematic-solver-owned and not a `RigidEntity`.
- [ ] Reject fixed/collision-disabled rigid fallback, post-build role
      relabelling, and any whole-stage import path that materializes a
      `KINEMATIC_VISUAL` prim in the rigid solver.
- [ ] Keep visual-only context out of rigid collision/contact/constraint state.
- [ ] Prove collidable imported runtime GLBs render and generate contact under
      an injected policy failure, while visual-only GLBs generate no contact.
- [ ] Reject a high-detail source mesh loaded at runtime, a collidable import
      with `none`, visual-only context with mesh/proxy collision, an over-budget
      runtime mesh, and an optional proxy exceeding
      [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2)
      limits without an accepted catalog exception.
- [ ] Preserve stable semantic identifiers and render visibility across role
  materialization.
- [ ] Test default and enabled visual-raycasting behavior explicitly.
- [ ] Reject or promote visual-only objects that overlap any conservative
  interaction envelope.
- [ ] Test deterministic simulation-time visual animation that remains outside
  the task region and produces no physics state; reject any visual trajectory
  whose swept volume touches the region.
- [ ] Produce the all-rigid versus tiered-materialization benchmark report.
- [ ] Record kinematic-solver and rigid-solver entity/geometry counts and prove
  visual-only context adds zero rigid entities/geometries in the tiered scene.
- [ ] Verify the same task-relevant collision, safety, and policy outcomes in
  both benchmark variants.
