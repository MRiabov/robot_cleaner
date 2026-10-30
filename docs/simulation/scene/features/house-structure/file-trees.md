# House structure file trees

## Owned

- `src/robot_cleaner/simulation/environment/residential/generation/architecture/shell.py`
  — walls, apertures, storey levels, and the structural boundaries.
- `src/robot_cleaner/simulation/environment/residential/generation/architecture/roofs.py`
  — pitched, hipped, and flat roofs, gables, and drainage members.
- `src/robot_cleaner/simulation/environment/residential/generation/architecture/features.py`
  — projected entries, bays, conservatory, and dormer geometry.
- `src/robot_cleaner/simulation/environment/residential/generation/architecture/common.py`
  — the house shell profile, front elevation planes, and apertures.
- `src/robot_cleaner/simulation/environment/residential/generation/site/extensions.py`
  — extension walls, heights, and the shared finished floor.
- `src/robot_cleaner/scene/model/residential/environment.py` — `BoxGeometry`,
  `GablePrismGeometry`, `HipRoofGeometry`, `SceneObject`.
- `src/robot_cleaner/scene/model/residential/aggregates.py` — the house
  aggregate and its compiler.
- `src/robot_cleaner/scene/model/residential/topology.py` — the job site
  topology.
- `src/robot_cleaner/simulation/openusd/building_structure.py` — the structural
  OpenUSD layer.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/scene/queries/spatial.py` for overlap and clearance.
- `src/robot_cleaner/scene/model/residential/anchors.py` for foundation,
  opening, and extension joins.
- The composition and validation order in
  [scene architecture](../../architecture.md).

## Generated

- Structural renders and OpenUSD layers under `artifacts/`, written per run.
- `tests/simulation/scene/features/house-structure/` — planned home for the
  feature-local tests; today they live in
  `tests/environment_generation/test_building_structure_stage.py` and
  `tests/general/scene/test_scene_aggregate_compiler.py`.
