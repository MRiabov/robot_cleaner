# Openings file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/openings/openings.py`
  — aperture assemblies, frames, reveals, sills, and pane members.
- `src/robot_cleaner/simulation/scene/features/openings/window_grid.py`
  — the weighted rectangular partition.
- `src/robot_cleaner/simulation/scene/features/openings/door_profiles.py`
  — panel profiles and door arrangements.
- `src/robot_cleaner/simulation/scene/features/openings/panes.py`
  — pane surfaces, partition checks, and front-elevation ownership.
- `src/robot_cleaner/simulation/scene/features/openings/soiling.py`
  — seeded pane soiling.
- `src/robot_cleaner/simulation/scene/features/openings/models.py` —
  `ResidentialPaneSurface`, `ResidentialPaneSoiling`, `PaneCleanability`,
  `PaneSoilingClass`, `PaneSoilingRegion`.
- `src/robot_cleaner/simulation/scene/features/openings/surfaces.py` —
  `PaneSurfaceBoundary`.
- `src/robot_cleaner/simulation/infrastructure/openusd/opening_assemblies.py` —
  the opening OpenUSD layer.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/infrastructure/construction/shell_common.py`
  for the front elevation planes and apertures.
- The
  [shared geometry primitives](../../../../shared/geometry/primitives/README.md)
  for `Vec3`, `Transform3D`, and bounds.
- The composition order in [scene architecture](../../architecture.md).

## Generated

- Door and window review renders and manifests under `artifacts/`, written per
  run.
- `tests/environment_generation/simulation/scene/features/openings/`: the
  feature-local tests.
