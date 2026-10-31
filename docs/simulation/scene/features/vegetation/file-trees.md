# Vegetation file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/vegetation/vegetation.py`
  — tree assemblies, support placement, hedge runs, hedge caps, and planter
  plants.
- `src/robot_cleaner/simulation/scene/features/vegetation/vegetation_mesh.py` —
  the procedural vegetation meshes.
- `src/robot_cleaner/simulation/scene/features/vegetation/models.py` —
  `VegetationGeometry` and `VegetationForm`.
- `src/robot_cleaner/simulation/infrastructure/openusd/vegetation.py` — the
  vegetation OpenUSD layer.
- `src/robot_cleaner/simulation/infrastructure/openusd/vegetation_assets.py` —
  the pinned imported foliage catalog and its members.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/features/front_garden/garden_models.py`
  for planting placement and support material.
- `src/robot_cleaner/simulation/scene/infrastructure/queries/spatial.py` for
  clearance and overlap.
- `src/robot_cleaner/simulation/scene/features/terrain/terrain.py`
  for the ground datum a member is grounded on.

## Generated

- Isolated and integrated vegetation renders and manifests under `artifacts/`,
  written per run.
- `tests/environment_generation/simulation/scene/features/vegetation/`: the
  feature-local tests.
