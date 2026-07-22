# M8 P1 Acceptance Remediation

Status: implementation evidence only; `P1` remains **Not accepted** until a
fresh independent reviewer evaluates the merged repair against the delivery
tracker.

## Repaired gaps

The independent review of merged PR #67 found that the previously green P1
implementation did not yet prove all of its tracker criteria.  This repair
makes the missing contracts observable:

- `ExtrudedPolygon` rejects zero, negative, infinite, and NaN height with the
  stable `MALFORMED_EXTRUSION` reason instead of a generic field-validation
  message.
- A region child is accepted only when every edge remains inside its parent.
  The compiler splits each child edge at parent-boundary intersections and
  tests the resulting intervals, so a chord that leaves a concave parent fails
  with `OUTSIDE_PARENT` even when all child vertices are inside.
- `HeightFieldReference` pairs return an explicit
  `HEIGHT_FIELD_PAIR_QUERY_UNSUPPORTED` result rather than failing while
  requesting a nonexistent finite bound.  Triangle-mesh references and
  explicit triangle meshes keep their intentionally conservative AABB query
  classification.
- Independent numeric fixtures now exercise every current shared geometry
  form: oriented box, extrusion, triangle-mesh reference, explicit triangle
  mesh, and height-field reference.
- The real Genesis fixture now records each runtime entity name and AABB beside
  the compiled bound, rejects a mismatch over `1e-6 m`, and records the
  maximum measured error in its machine-readable manifest.

## Fresh implementation review evidence

Run from the repair worktree:

```bash
uv run pytest tests/environment_generation/test_scene_geometry_kernel.py \
  tests/environment_generation/test_scene_spatial_queries.py \
  tests/general/scene/test_residential_region_tree.py \
  tests/genesis/geometry/test_geometry_contract_fixture.py -q
just render-m8-p1-fixture /tmp/m8-p1-acceptance-repair-final
```

The P1 fixture render is a real Genesis raster, not a bounds projection.  It
shows the native terrain patch, nested transform boxes, pitched member,
extruded gable, and imported mesh.  It is only evidence for P1 geometry
materialization; it makes no material, UV, glass, lighting, or LOD claim.

The fixture requests a double-sided neutral diagnostic surface for its mesh
forms, so a one-sided renderer cannot hide the imported mesh or extrusion
during this geometry-only review.  This does not change the runtime material
policy for residential objects.

Genesis logs a `Mesh is not watertight` warning while materializing the native
height-field.  A terrain-only Genesis reproduction emits the same diagnostic,
so it is not evidence of a defective fixture OBJ.  The fixture's generated OBJ
files remain independently closed and winding-consistent when inspected with
`trimesh`; the native terrain collider is the source of the warning.  The
reviewer must still inspect the fresh raster and manifest at original detail.
