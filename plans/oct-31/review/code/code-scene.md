# Scene code critique

Status (2026-10-31): open. Read-only. Code at `a16402e0`; nothing under `src/`
or `scripts/` was changed.

Scope: the scene specification the MuJoCo builder must consume, the terrain
authority, physical material data, prepared assets, parent-child structure, and
the benchmark builder. The backend contract and clock are in
[simulation](code-simulation.md); the policy features are in
[policy and runtime](code-policy-runtime.md).

The short answer: the scene specification is a good geometric and semantic
description, but it is **not a physics specification**. It does not say which
objects are terrain, what a dynamic object weighs, how materials rub, which
prepared asset belongs to which semantic id, or how a child object follows its
parent. The MuJoCo builder would have to invent those, and the benchmark builder
already invents some of them.

## SCNC-1 · Terrain membership is still exporter-local

**Severity:** blocker.

**Where:** `src/robot_cleaner/simulation/scene/models.py:178` (`SceneObject` has
no terrain field);
`src/robot_cleaner/simulation/infrastructure/openusd/street_base.py:33`
(`O1_TERRAIN_BOUND_SURFACE_IDS`), `.../front_garden_access.py:19` (`O5`),
`.../backyard_access.py:40` (`O6`);
`src/robot_cleaner/simulation/genesis/environment/final_runtime.py:165` uses
`O1 | O5`, while
`src/robot_cleaner/simulation/genesis/environment/loading.py:198` and `:322` use
`O6`.

**What the code does.** The scene object has a `kind`, a `material`, an
`interaction_role`, and a `parent_id`, but no field that says "this object is a
region of the one height field". The exporter modules decide it with frozensets,
and the two builders already disagree about `garden.rear-ground`.
`site.footpath`, `site.kerb`, and `site.verge` are in no set, so they remain
slabs with a `0.05 m` void beneath them.

**Why it matters.**
[Terrain ADR 03](../../../../docs/simulation/scene/features/terrain/ADR.md#03-the-scene-declares-which-objects-are-regions-of-the-height-map)
decides that the scene declares membership and every consumer reads it. The
MuJoCo builder is a third consumer; if it reads a frozenset, it becomes the
third authority and will reproduce the benchmark's `0.10` to `0.15 m` lips and
the `0.76 m` drive stop. The benchmark's own failure note says exactly this.

**Recommendation.** Implement terrain membership in `ResidentialSceneSpec`
before `MJ-0`, delete `O1`/`O5`/`O6`, and make the exporter, the Genesis loader,
the validator, and the MuJoCo builder read the field. Add a test that exactly
one terrain entity is created and that every declared region is aliased to it,
not a second ground body. This is the plan's hard precondition, and the code
shows why it is hard.

## SCNC-2 · The scene specification is not physics-complete

**Severity:** high.

**Where:** `src/robot_cleaner/simulation/scene/models.py:178` (`SceneObject`),
`src/robot_cleaner/simulation/scene/infrastructure/materials.py:6`
(`SurfaceMaterial` is a semantic enum); the benchmark's
`scripts/benchmarks/mujoco/residential_scene.py:137` hardcodes
`friction=[0.8, 0.005, 0.0001]`, `:148` hardcodes `mass=8.0`, and `:74`
(`add_scene`) assigns those per object.

**What the code does.** A `SceneObject` has geometry, a semantic material, a
role, an owner, a parent, and tags. It has no mass, no density, no inertia, no
friction, no restitution, and no contact parameters. The benchmark fills the gap
with constants: every static object uses `0.8` friction, every dynamic object
weighs `8.0 kg`, and the terrain uses a default. The hardware-definition
parameter set has wheel and ground estimates, but no scene-object material
table.

**Why it matters.** A `DYNAMIC_RIGID` object's response is set by its mass and
friction; a static object's by friction and contact stiffness. If the MuJoCo
builder picks constants, two backends can disagree about the same scene, and a
recorded collision outcome cannot be attributed to the scene. It also makes the
"one versioned parameter set" rule false for the scene side: the robot has a
parameter set, the scene has literals.

**Recommendation.** Add a versioned P0 material and mass mapping to the scene
side, or a documented constant table with its revision, and have the builder
read it. At minimum, name the table and its owner in the builder PR; do not
leave `mass=8.0` in a production path. Test one dynamic object's mass and one
ground contact pair against the table.

## SCNC-3 · Prepared assets and generated-scene parity are outside the specification

**Severity:** high.

**Where:**
`src/robot_cleaner/simulation/genesis/environment/final_runtime.py:141` loads
`load_o7_vegetation_catalog`, `:153` loads `load_o7_runtime_meshes` and
`load_o8_runtime_meshes`, and `:158` loads textures from `o7_asset_root` and
`o8_asset_root`; `ResidentialSceneSpec` has no prepared-asset field;
`src/robot_cleaner/simulation/genesis/geometry/parity.py:200` sets
`expected_prim_count=5`.

**What the code does.** The integrated scene adds O7 and O8 assets from roots
outside the scene artifact bundle. The specification describes the semantic
objects, but not which prepared mesh or texture belongs to which id. The only
neutral-to-native parity check is a five-prim fixture with a `1e-6 m` AABB
tolerance. There is no generated-scene bounds check per semantic id.

**Why it matters.**
[Simulation ADR 07](../../../../docs/simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)
says the spec is the physics input, the stage is the render, and the two are
compared by a bounds check per semantic id. The code has the first two in the
loader and the third only on a fixture. The MuJoCo builder cannot attach the
prepared assets from the spec, so it would either skip them or read the same
external roots, and the runtime scene and the review render would diverge. The
plan's `MJ-3a` says "attach prepared O7/O8 assets by semantic id"; the spec has
nowhere to put that.

**Recommendation.** Put the prepared-asset references in the specification or in
a manifest the builder and exporter both read, pinned by the asset-store lock
manifest. Add the generated-scene bounds comparison per semantic id and a
refusal for a mismatch. Test one imported asset that is present in the spec, the
stage, and the physics build.

## SCNC-4 · The benchmark builder skips polygon panes and flattens the hierarchy

**Severity:** high.

**Where:** `scripts/benchmarks/mujoco/residential_scene.py:74` (`add_scene`),
`:102` loops `scene.objects`, `:128` maps
`GablePrismGeometry`/`HipRoofGeometry`, `:135` maps
`BoxGeometry`/`VegetationGeometry`, and `:145` sends every other geometry to
`skipped_visual`; `SceneObject.parent_id` at
`src/robot_cleaner/simulation/scene/models.py:196` is never read.

**What the code does.** The benchmark builder handles two geometry families. A
`PolygonPaneGeometry` — the exact non-rectangular pane the glazing feature
produces — falls into the `_` branch and is skipped. Every surviving object is
added to `worldbody` as a world geom or a free body; `parent_id` is ignored.
The benchmark's own note says it maps every scene object to a body.

**Why it matters.** The benchmark is the closest thing to a MuJoCo scene builder
in the tree, and the plan says to extract it. Extracting it as-is would make
complex glazing panes non-collidable and would lose the parent-child structure
that attached objects and moving openings need. The benchmark's `0.76 m` drive
stop and the ground lips are already known; the skipped panes are a second
class of missing geometry.

**Recommendation.** The production builder must handle `PolygonPaneGeometry` as
a thin extruded convex mesh, and must preserve `parent_id` when it creates
bodies. Keep the benchmark as a harness over the package, not as the package.
Test one non-rectangular pane and one child object; compare their bounds with
the stage. If a geometry family is deliberately visual-only, name it and add it
to the parity exemption; do not let the `_` branch decide.

## What this means for the plan

- `SCNC-1` is a hard precondition to `MJ-0`, as the plan says. It is also a
  scene-epic change, not a migration change; the two must not both define the
  authority.
- `SCNC-2` and `SCNC-3` are `MJ-0`/`MJ-3a` data-model work. A builder PR that
  only maps geometry will leave the physics under-specified.
- `SCNC-4` is the concrete reason `MJ-0` must extract the benchmark builder
  rather than copy it.

The plan's "what it builds from" table is right about the mapping; the code
shows that the specification does not yet carry the inputs the mapping needs.
