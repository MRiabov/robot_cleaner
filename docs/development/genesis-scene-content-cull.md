# Plan: cull unseen / untraversed geometry from Genesis scene builds

## Goal

Stop compiling/rendering geometry and collision that the robot will never
see or traverse, **mode-aware**: a physics/eval build keeps everything the task
depends on; a visual/render build keeps only what a camera sees. Nothing may
weaken physics/contact evidence the robot task actually depends on.

## What the build does today (grounded)

**Single entry point:** `build_usd_fixture_scene(...)`
(`simulation/genesis/geometry/openusd.py:137`). It already has one binary mode
flag, `visual_only` (default `False`, `openusd.py:169`):

- Terrain morph: `collision=not visual_only` and `gs.materials.Kinematic() if
  visual_only` (`openusd.py:358,365-366`).
- Non-terrain entities: `KINEMATIC_VISUAL` → always Kinematic/collision-free;
  `STATIC_COLLIDABLE`/`DYNAMIC_RIGID` → Rigid + collision unless `visual_only`
  (`openusd.py:526-548`).

**`InteractionRole`** (`scene/model/residential/environment.py:43-48`) has
exactly three variants: `DYNAMIC_RIGID`, `STATIC_COLLIDABLE`,
`KINEMATIC_VISUAL`. Only the first two carry collision.

**Terrain 193² / 48 m × 48 m / 148,992-face collidable SDF**
(`simulation/genesis/environment/terrain/residential.py:23-33`):
`_ORIGIN_M=(-16,-16)`, `_SUBTERRAIN_SIZE_M=(8,8)`, `_SUBTERRAIN_COUNT=(6,6)`,
`_HORIZONTAL_SCALE_M=0.25` → `6*32+1 = 193` samples/axis. The full field becomes
a watertight collidable SDF **only on `visual_only=False` paths**. There is **no
robot-workspace crop** today; only the SDF *lattice resolution* is bounded
(`terrain_sdf_resolution=16`, `final_runtime.py:80,189`, `loading.py:64`).

### Callers, classified

| Caller | Mode | Notes |
|---|---|---|
| `environment/final_runtime.py:166` `load_m8_final_runtime_scene` | **ONLINE physics/eval** | Robot runtime. BUT builds full visual dressing: `static_collidable_visuals=True`, textures, `visual_batch_key_resolver`, `review_lighting=True`, vegetation. Wastes compile/render on `KINEMATIC_VISUAL` dressing the eval loop never needs. |
| `environment/loading.py:174` `load_registered_residential_bundle` | **ONLINE physics/eval** | Production LOAD-1. Collidable terrain + static aggregate + KINEMATIC_VISUAL entities kept as KinematicEntity (no textures). |
| `environment/loading.py:338` reset-ablation | ONLINE (diagnostic) | Collider subset already. |
| `geometry/loading.py:73` | ONLINE | Registered-bundle loader. |
| `geometry/parity.py:291,594` | Parity harness | MUST NOT change: asserts collision, AABB, `robot_within_terrain_xy`. |
| all `environment/review/*`, `residential_preview`, `sensor_capture`, `final_scene` | **OFFLINE `visual_only=True`** | Terrain already kinematic + collision-free. |

## The two improvements (user's 90%)

### Improvement A — granular cull toggles (NOT a blanket mode)

Per user: don't collapse everything into one physics/visual mode enum. Provide
**independent, composable toggles** so a caller can, e.g., render fast *with*
textures but *without* O9 dressing. Keep `visual_only` as the collision master
switch (unchanged for parity + review callers), and add a small options object
to `build_usd_fixture_scene`:

```python
@dataclass(frozen=True)
class SceneContentToggles:
    include_kinematic_visuals: bool = True   # KINEMATIC_VISUAL entities at all
    include_textures: bool = True            # surface/uv resolvers, opacity, runtime textures
    include_o9_dressing: bool = True         # O9 neighbourhood / vegetation visual cards
    include_review_lighting: bool = True     # VisOptions lighting/shadows block
    include_surround_terrain_visual: bool = True  # low-poly surrounding ring (visual only)
```

Defaults = today's behaviour (all `True`), so every existing caller and the
parity fixture are byte-identical unless they opt out.

**Presets on top of the granular toggles (not instead of them).** Named
classmethod factories return a `SceneContentToggles` for common combinations;
callers may still override any individual field afterwards
(`replace(toggles, include_textures=True)`):

Three named presets (user request):

```python
@classmethod
def physics_eval_only(cls) -> "SceneContentToggles":
    # colours + collidables only; all KINEMATIC_VISUAL gone
    return cls(
        include_kinematic_visuals=False,
        include_textures=False,
        include_o9_dressing=False,
        include_review_lighting=False,
        include_surround_terrain_visual=False,
    )

@classmethod
def rendering(cls) -> "SceneContentToggles":
    return cls()  # full dressing (today's behaviour)

@classmethod
def fast_rendering(cls) -> "SceneContentToggles":
    # cameras see a dressed scene, but drop the heaviest work:
    # keep visuals + textures, drop O9 neighbourhood dressing and
    # the low-poly surround ring stays coarse.
    return cls(
        include_o9_dressing=False,
        include_review_lighting=False,
    )
```

`final_runtime.py` uses `physics_eval_only()` for non-viewer/non-benchmark eval
builds and `rendering()` when a viewer/benchmark camera is present.
`fast_rendering()` is available for quick dressed previews. Any preset can still
be field-overridden (e.g. `replace(fast_rendering(), include_textures=False)`)
so "textures on, O9 off" and similar combinations remain expressible.

Enforcement points inside `build_usd_fixture_scene`:

- `include_kinematic_visuals=False` → in the per-entry loop
  (`openusd.py:497-735`) skip every entry with `interaction_role is
  KINEMATIC_VISUAL` that is not `terrain_bound` — never `add_entity`. They carry
  no collision (`openusd.py:544-548`), so contact evidence is unchanged. Also
  skip the visual-batch pass (`openusd.py:465-487`) for those ids.
- `include_textures=False` → bypass `surface_resolver`, `review_uv_resolver`,
  `surface_opacity_textures`, `runtime_textures`; fall back to flat colours.
- `include_review_lighting=False` → drop the `review_lighting` VisOptions branch
  (`openusd.py:303-313`).
- `include_o9_dressing` is enforced at the **caller** (`final_runtime.py` /
  `final_scene.py`) by widening `excluded_visual_semantic_ids` to the O9 /
  vegetation visual set (mechanism already exists:
  `_excluded_development_visual_ids`, `o7_occluded_foliage_visual_ids`), so no
  new export path is needed.

**Wiring / default recommendation (confirmed: `final_runtime` only):**
`final_runtime.py` selects a lean toggle set for non-viewer / non-benchmark eval
builds:

```python
include_kinematic_visuals=False, include_textures=False,
include_o9_dressing=False, include_review_lighting=False
```

When `show_viewer` or `add_benchmark_camera` (a human/camera actually looks),
pass the full-dressing toggles (today's behaviour). `_validate_runtime_roles`
(`final_runtime.py:343`) is updated to expect the culled entity set when
`include_kinematic_visuals` is false. **`loading.py` is left unchanged** —
production LOAD-1 + OBS-1 binding may consume visual semantic ids for
segmentation.

### Improvement B — split terrain by collision role

The user's design: a collidable RigidEntity only where the robot goes, and a
low-poly KinematicEntity for the surrounding terrain.

Today the whole 193² / 48 m × 48 m field is ONE collidable RigidEntity SDF
(~148,992 faces) — the +10 s compile. The robot only traverses a small central
band (the flat/supported lot: `terrain_kernel._SUPPORTED_RECTANGLES`, local
≈ 0.8–11.2 m × 0.4–13.5 m around the house; the graded case adds the frontage
run). We split terrain by region and mode:

1. **Collidable terrain = reachable workspace only.** Emit a RigidEntity
   heightfield mesh covering only a bounded rectangle around the reachable area,
   derived from existing spec data (no new spec): union of `house.main` /
   `house.foundation.plinth` `world_bounds`, `terrain_bound` surface footprints
   (driveway/paths/road), and `access_plan.spawn_candidates` / traversable
   `regions` (`scene/model/residential/regions.py:84`), padded by a margin. The
   authoritative 193² `height_samples` still drive `height_at_m` for
   cameras/spawn; only the *collision* mesh is cropped to this rectangle. Reuse
   `write_ci_heightfield_mesh` (`geometry/terrain_proxy.py`) restricted to the
   cropped index window. This is the sharp cut the user asked for — collision
   faces drop roughly in proportion to (reachable area / 48²), a large win.

2. **Surrounding terrain = KinematicEntity, low-poly, VISUAL modes only.** The
   ring outside the reachable rectangle is added as one (or a few)
   collision-free KinematicEntity heightfield mesh(es), decimated to a coarse
   grid ("who needs high-poly surrounding terrain?"). In PHYSICS_EVAL it is
   omitted entirely (never seen, never traversed). In VISUAL_RENDER /
   DRESSED_RUNTIME it is present but low-poly so cameras still see continuous
   ground.

3. **Permanent terrain crop (per user): the collidable RigidEntity is always
   reduced.** Unlike the Improvement-A toggles, the terrain-collision crop is
   not mode-gated — the reachable-rectangle collidable RigidEntity replaces the
   full 193² collidable field on every online residential build that supplies a
   reachable rectangle. The rectangle is **derived from spec** at the caller:
   union of `house.main` / `house.foundation.plinth` `world_bounds`,
   `terrain_bound` surface footprints, and `access_plan.spawn_candidates` /
   traversable `regions`, padded by a safety margin (≥ robot footprint + a few
   metres). A small helper `reachable_terrain_bounds(specification)` computes
   it.

4. **Knobs on `build_usd_fixture_scene`:**
   `terrain_collision_bounds: Bounds2D | None` (reachable rectangle; `None`
   keeps today's full collidable field — used ONLY by the parity fixture and any
   caller that must retain full-extent collision),
   `terrain_surround_visual_grid_size: int | None` (decimation for the
   surrounding KinematicEntity ring, visual modes only).

**Parity safety:** the P2 parity fixture
(`geometry/parity.py:588-662`, `p1_native_terrain_spec` 8×8 flat) passes NO
`terrain_collision_bounds`, so it keeps the full collidable terrain and its
`robot_within_terrain_xy` assertion is unaffected. The crop is applied by the
residential online callers (`final_runtime.py`, and `loading.py` if we later opt
in), each passing a spec-derived rectangle; the parity/native-site harness is
untouched. A new focused test asserts: (a) robot + all traversable spawn points
lie inside `terrain_collision_bounds`; (b) the collidable terrain entity is a
RigidEntity and the surrounding ring is KinematicEntity/collision-free;
(c) cropped-terrain contact behaviour under the robot matches the full-terrain
baseline within tolerance.

## Files to change

1. `simulation/genesis/geometry/openusd.py` —
   - Add `SceneContentToggles` (granular, defaults preserve today).
   - Enforce `include_kinematic_visuals` / `include_textures` /
     `include_review_lighting` in the entry loop, visual-batch pass, and
     VisOptions block.
   - Add `terrain_collision_bounds` + `terrain_surround_visual_grid_size`:
     when a rectangle is given, build the collidable terrain from the cropped
     index window (reuse `write_ci_heightfield_mesh`, restricted window) as the
     RigidEntity, and add the surrounding ring as decimated collision-free
     KinematicEntity mesh(es) in visual modes.
2. `simulation/genesis/environment/final_runtime.py` —
   - Compute `reachable_terrain_bounds(specification)` (new small helper, spec-
     derived) and always pass it as `terrain_collision_bounds`.
   - Pass lean `SceneContentToggles` for non-viewer/non-benchmark eval; full
     toggles when `show_viewer`/`add_benchmark_camera`.
   - Update `_validate_runtime_roles` to expect the culled set when
     `include_kinematic_visuals` is false.
3. `simulation/genesis/environment/terrain/residential.py` or a new
   `terrain/reachable.py` — `reachable_terrain_bounds(...)` + the cropped-window
   heightfield helper shared with `openusd.py`.
4. `loading.py` — **unchanged** this PR (documented decision).
5. New test in `tests/genesis/environment/` for terrain split + toggle
   behaviour.

## Tests to run (`just` recipes)

- `just check` (lint/format — the requested fast gate).
- `just test-genesis` — runs `tests/genesis` with
  `GENESIS_CI_TERRAIN_GRID_SIZE=16`; covers
  `tests/genesis/environment/test_final_runtime_control.py`,
  `test_residential_load_contract.py`, `test_residential_load_fixture.py`,
  `test_ci_terrain_proxy.py`, `test_final_scene_camera_contract.py`, and
  `tests/genesis/geometry/` incl. the P2 parity fixture.
- Targeted: `test_final_runtime_control.py`,
  `test_geometry_contract_fixture.py`, and any parity/terrain-evidence tests, to
  confirm PHYSICS_EVAL role counts and that parity (`verify_p2_fixture_parity`)
  is unchanged.

## Base / drift note (branched from origin/main @ 4fe540b)

Local `main` was 5 commits stale; `origin/main` is the current integration
branch and is the correct base. The Blender offline-renderer stage-2 migration
is NOT merged to `origin/main` (lives on feature branches) — consistent with
this being a standalone optimization.

`terrain/residential.py` changed on origin/main (PR #220, adapter **v11**):

- Removed `_CENTRAL_FLAT_PATCHES`; the selected terrain family is now
  materialized across the whole lot, so spawn qualification must find support on
  the real field. → the collidable crop MUST keep every spawn/traversal point
  collidable; test (a) enforces this.
- New `_compile_level_support_height_map(samples, controlled_objects)` binds
  `house.foundation.plinth` / `house.main` / `terrain.driveway` /
  `terrain.entrance-path` footprints to exact samples via a `nearest()` index
  mapping. Reuse this object set + index mapping to seed
  `reachable_terrain_bounds`.
- Terrain constants (`_ORIGIN_M`, `_SUBTERRAIN_*`, `_HORIZONTAL_SCALE_M`,
  193²/48 m) are unchanged.

## Acceptance

- Parity + collision evidence unchanged (P2 report identical; contact counts,
  AABB errors, `robot_within_terrain_xy` all hold).
- PHYSICS_EVAL online build creates zero non-terrain `KinematicEntity`.
- Terrain collision compile time drops when `terrain_collision_grid_size` is
  set, with the authoritative 193² samples still driving `height_at_m`.
- Review/render paths byte-identical (they stay VISUAL_RENDER).
