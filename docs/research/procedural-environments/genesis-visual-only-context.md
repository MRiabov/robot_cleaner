# Genesis Visual-Only Context Research

Status: Verified against the pinned `genesis-world==1.2.2`
Added: 2026-07-12
Applies to: [P0 procedural residential environments](../../software/implementation-plan.md#milestone-8-procedural-residential-environment-generation)

## Source

The project owner identified [Genesis discussion
#2517](https://github.com/Genesis-Embodied-AI/genesis-world/discussions/2517).
In that discussion, a Genesis collaborator explains that visualization still
invokes kernels and compilation cannot be eliminated, but recommends
`KinematicEntity` (`Avatar`) instead of `RigidEntity` for visualization-only
content because it compiles much faster. The linked [Genesis PR
#2522](https://github.com/Genesis-Embodied-AI/genesis-world/pull/2522) migrated
`gs view` to kinematic entities to reduce compile time and was merged on
2026-03-10.

The installed pinned package exposes `gs.materials.Kinematic`. Its material
contract states that kinematic entities are rendered but do not participate in
physics simulation, collision detection, or constraint solving. It also states
that raycaster sensors ignore them by default unless
`use_visual_raycasting=True` includes their visual mesh in the raycaster BVH.

## Terminology

Use **visual-only kinematic context** or `KINEMATIC_VISUAL`, not
“non-intersectable,” in implementation contracts. “Non-intersectable” can be
misread as geometry that prevents intersection. The intended object is visible
but non-collidable and absent from rigid-body contact/constraint computation.

## Materialization Roles

The neutral scene specification assigns every object one explicit interaction
role:

- `DYNAMIC_RIGID`: robot or movable task object whose dynamics/contact matter.
- `STATIC_COLLIDABLE`: terrain, facade, boundary, obstacle, protected object,
  or other static geometry that the robot could contact or whose collision is
  required by a scenario.
- `KINEMATIC_VISUAL`: external context that must render but is provably outside
  every robot/task interaction envelope and is not used as physics evidence.

These names describe the neutral contract. The Genesis adapter maps
`KINEMATIC_VISUAL` to `gs.materials.Kinematic()` when the pinned version and
selected morph support it.

## Conservative Classification Rule

An object may be `KINEMATIC_VISUAL` only when it lies outside the conservative
union of:

- The semantic `stay_region` plus boundary/uncertainty buffer.
- Every declared chassis route and clearance envelope.
- Stabilizer deployment, preload, and failure/retraction swept volumes.
- Mast, cleaning-head, hose, and tool swept volumes over allowed and recovery
  poses.
- Fault-stop, controlled-recovery, reversing, and local manual-transit envelopes
  represented by the scenario.
- Contact, force, support, stability, collision, protected-object, and
  raycast-sensor tests that require physical/collision geometry.

Property walls, gates, parked vehicles, trees, poles, neighbouring structures,
or street objects remain `STATIC_COLLIDABLE` whenever any plausible robot or
mast envelope can reach them. Being outside the target job or owned by a
neighbour does not by itself make an object visual-only.

Farther houses, roofs, vegetation, vehicles, road/street context, skyline, and
other neighbourhood dressing may be `KINEMATIC_VISUAL` when the above proof
passes. Their neutral semantic geometry remains available to rendering,
ground-truth evaluation, and boundary/perception datasets, but runtime physics
must not rely on contact with them.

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
- `DYNAMIC_RIGID`: likewise uses a decimated rendered-and-collidable runtime mesh
  when its motion/contact dynamics are an explicit scenario requirement.
- `proxy`: an optional exception for a collidable role when the decimated runtime
  mesh still exceeds a measured collision budget or behaves unreliably. The
  visible GLB remains and collision moves to a separately reviewed conservative
  primitive/convex proxy.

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

## Implementation Checklist

- [ ] Add the neutral interaction-role enum and require it for every generated
  object.
- [ ] Implement the conservative interaction-envelope classifier with stable
  promotion/rejection reasons.
- [ ] Map `KINEMATIC_VISUAL` to `gs.materials.Kinematic()` inside the Genesis
  adapter only.
- [ ] Keep visual-only context out of rigid collision/contact/constraint state.
- [ ] Prove collidable imported runtime GLBs render and generate contact under an
  injected policy failure, while visual-only GLBs generate no contact.
- [ ] Reject a high-detail source mesh loaded at runtime, a collidable import with
  `none`, visual-only context with mesh/proxy collision, an over-budget runtime
  mesh, and an optional proxy exceeding Decision 0005 limits without an accepted
  catalog exception.
- [ ] Preserve stable semantic identifiers and render visibility across role
  materialization.
- [ ] Test default and enabled visual-raycasting behavior explicitly.
- [ ] Reject or promote visual-only objects that overlap any conservative
  interaction envelope.
- [ ] Produce the all-rigid versus tiered-materialization benchmark report.
- [ ] Verify the same task-relevant collision, safety, and policy outcomes in
  both benchmark variants.
