# House structure file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/house_structure/shell.py`
  — walls, apertures, storey levels, and the structural boundaries.
- `src/robot_cleaner/simulation/scene/features/house_structure/roofs.py`
  — pitched, hipped, and flat roofs, gables, and drainage members.
- `src/robot_cleaner/simulation/scene/features/house_structure/projected_entries.py`
  — projected entries and porches.
- `src/robot_cleaner/simulation/scene/infrastructure/construction/shell_common.py`
  — the house shell profile, front elevation planes, and apertures.
- `src/robot_cleaner/simulation/scene/features/house_structure/extensions.py`
  — extension walls, heights, and the shared finished floor.
- `src/robot_cleaner/simulation/scene/features/house_structure/models.py` —
  `BoxGeometry`, `GablePrismGeometry`, `HipRoofGeometry`.
- `src/robot_cleaner/simulation/scene/models.py` — `SceneObject`.
- `src/robot_cleaner/simulation/scene/features/house_structure/aggregates.py` —
  the house aggregate.
- `src/robot_cleaner/simulation/scene/infrastructure/assembly/aggregates.py` —
  the aggregate compiler.
- `src/robot_cleaner/simulation/scene/infrastructure/topology.py` — the job site
  topology.
- `src/robot_cleaner/simulation/infrastructure/openusd/building_structure.py` —
  the structural OpenUSD layer.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/infrastructure/queries/spatial.py` for
  overlap and clearance.
- `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` for foundation,
  opening, and extension joins.
- The composition and validation order in
  [scene architecture](../../architecture.md).

## Generated

- Structural renders and OpenUSD layers under `artifacts/`, written per run.
- `tests/environment_generation/simulation/scene/features/house_structure/`
  and `tests/general/simulation/scene/features/house_structure/`: the
  feature-local tests.
