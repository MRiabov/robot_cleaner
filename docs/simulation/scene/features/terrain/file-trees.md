# Terrain file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/terrain/terrain.py`
  — profile selection, frontage datums, grade transitions, terrain objects.
- `src/robot_cleaner/simulation/scene/features/terrain/terrain_kernel.py`
  — the contiguous numeric lattice and its material relief.
- `src/robot_cleaner/simulation/scene/features/terrain/models.py` —
  `HeightFieldTerrain`, `FrontageGroundProfile`, `ResidentialTerrainProfile`,
  and `VerticalExtentBand`.
- `src/robot_cleaner/simulation/scene/infrastructure/queries/surfaces.py` —
  support and clearance answers.
- `src/robot_cleaner/simulation/infrastructure/openusd/terrain_evidence.py` —
  recorded height, normal, grade, and support comparisons for review.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- The
  [shared geometry primitives](../../../../shared/geometry/primitives/README.md)
  for `Point2D` and `Polygon2D`.
- `src/robot_cleaner/simulation/scene/infrastructure/materials.py` for
  `SurfaceMaterial`.
- The scene assembly and validation order in
  [scene architecture](../../architecture.md).

## Generated

- `data/` and `artifacts/` terrain manifests and renders, written per run and
  never committed.
- `tests/general/simulation/scene/features/terrain/`: the feature-local
  tests.
