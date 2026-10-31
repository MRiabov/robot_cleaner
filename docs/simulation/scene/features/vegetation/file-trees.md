# Vegetation file trees

## Owned

- `src/robot_cleaner/simulation/environment/residential/generation/site/vegetation.py`
  — tree assemblies, support placement, hedge runs, hedge caps, and planter
  plants.
- `src/robot_cleaner/simulation/scene/features/vegetation/vegetation_mesh.py` —
  the procedural vegetation meshes.
- `src/robot_cleaner/simulation/scene/features/vegetation/models.py` —
  `VegetationGeometry` and `VegetationForm`.
- `src/robot_cleaner/simulation/openusd/vegetation.py` — the vegetation OpenUSD
  layer.
- `src/robot_cleaner/simulation/openusd/vegetation_assets.py` — the pinned
  imported foliage catalog and its members.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/features/front_garden/garden_models.py`
  for planting placement and support material.
- `src/robot_cleaner/simulation/scene/infrastructure/queries/spatial.py` for
  clearance and overlap.
- `src/robot_cleaner/simulation/environment/residential/generation/site/terrain.py`
  for the ground datum a member is grounded on.

## Generated

- Isolated and integrated vegetation renders and manifests under `artifacts/`,
  written per run.
- `tests/simulation/scene/features/vegetation/` — planned home for the
  feature-local tests; today they live in
  `tests/environment_generation/test_residential_vegetation.py`,
  `tests/environment_generation/test_vegetation_assets.py`, and
  `tests/environment_generation/test_vegetation_stage.py`.
