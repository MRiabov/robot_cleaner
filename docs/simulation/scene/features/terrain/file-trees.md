# Terrain file trees

## Owned

- `src/robot_cleaner/simulation/environment/residential/generation/site/terrain.py`
  — profile selection, frontage datums, grade transitions, terrain objects.
- `src/robot_cleaner/simulation/environment/residential/generation/site/terrain_kernel.py`
  — the contiguous numeric lattice and its material relief.
- `src/robot_cleaner/scene/model/residential/environment.py` —
  `HeightFieldTerrain` and `ResidentialTerrainProfile`.
- `src/robot_cleaner/scene/model/geometry.py` — `ElevationBand`.
- `src/robot_cleaner/scene/queries/surfaces.py` — support and clearance answers.
- `src/robot_cleaner/simulation/openusd/terrain_evidence.py` — recorded height,
  normal, grade, and support comparisons for review.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/contracts/jobs/navigation.py` for `Point2D` and
  `Polygon2D`.
- `src/robot_cleaner/scene/model/materials.py` for `SurfaceMaterial`.
- The scene assembly and validation order in
  [scene architecture](../../architecture.md).

## Generated

- `data/` and `artifacts/` terrain manifests and renders, written per run and
  never committed.
- `tests/simulation/scene/features/terrain/` — planned home for the
  feature-local tests; today they live in
  `tests/general/simulation/test_residential_terrain_kernel.py` and
  `tests/environment_generation/test_street_base_stage.py`.
