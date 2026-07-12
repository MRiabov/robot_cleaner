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

## Imported Render Mesh Versus Collision Proxy

An imported object's detailed or decimated render mesh is never its collision
mesh. The rules are:

- `KINEMATIC_VISUAL`: render the selected decimated LOD through a kinematic
  visual entity and create no collision proxy, rigid shape, contact, or
  constraint state.
- `STATIC_COLLIDABLE`: render the selected decimated GLB with collision disabled
  and create a separate invisible conservative primitive/convex proxy for
  collision. The proxy is deliberately simple because the robot is required to
  avoid touching the object, not reproduce its detailed contact surface.
- `DYNAMIC_RIGID`: use only where movement/contact dynamics are an explicit
  scenario requirement; its collision representation remains a separately
  reviewed coarse proxy unless a narrower requirement proves more detail is
  necessary.

Cars do not need collision meshes for mirrors, wheel wells, handles, or body
creases. Bicycles do not need spoke, chain, pedal, or tube-level collision.
Trees do not need foliage triangles in physics. Conservative envelopes capture
the clearance the robot, mast, stabilizers, and tools must preserve. Collision
proxies are visible only in diagnostic overlays and have separate catalog IDs
and hashes from the render LOD.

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
- [ ] Prove imported render GLBs have collision disabled and collidable imports
  contact only their separate proxy geometry.
- [ ] Reject any source/render mesh assigned as collision, any proxy added to
  `KINEMATIC_VISUAL`, and any proxy exceeding the Decision 0005 complexity
  limits without an accepted catalog exception.
- [ ] Preserve stable semantic identifiers and render visibility across role
  materialization.
- [ ] Test default and enabled visual-raycasting behavior explicitly.
- [ ] Reject or promote visual-only objects that overlap any conservative
  interaction envelope.
- [ ] Produce the all-rigid versus tiered-materialization benchmark report.
- [ ] Verify the same task-relevant collision, safety, and policy outcomes in
  both benchmark variants.
