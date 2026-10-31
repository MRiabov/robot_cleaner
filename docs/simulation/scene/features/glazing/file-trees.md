# Glazing file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/glazing/decorative_window_grids.py`
  — between-glass and printed bar members.
- `src/robot_cleaner/simulation/scene/features/glazing/operable_windows.py`
  — operating sections, moving frames, and hardware.
- `src/robot_cleaner/simulation/scene/features/glazing/projected_glazing.py`
  — bays, corner windows, dormers, clerestories, and conservatory glazing.
- `src/robot_cleaner/simulation/scene/features/glazing/operable_window_models.py`
  — `OperableWindowState`, `WindowOperatingStyle`, `WindowHingeEdge`.
- `src/robot_cleaner/simulation/scene/features/glazing/models.py` —
  `PolygonPaneGeometry`.
- `src/robot_cleaner/simulation/scene/features/glazing/motion_geometry.py` —
  motion frame geometry.
- `src/robot_cleaner/simulation/infrastructure/openusd/complex_glazing.py` — the
  glazing OpenUSD layer.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/features/openings/models.py` for the pane
  surface contract.
- `src/robot_cleaner/simulation/scene/infrastructure/construction/shell_common.py`
  for apertures and front elevation planes.
- The composition order in [scene architecture](../../architecture.md).

## Generated

- Glazing review renders, motion clips, and manifests under `artifacts/`,
  written per run.
- `tests/environment_generation/simulation/scene/features/glazing/` and
  `tests/general/simulation/scene/features/glazing/`: the feature-local tests.
