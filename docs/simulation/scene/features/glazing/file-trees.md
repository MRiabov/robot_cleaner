# Glazing file trees

## Owned

- `src/robot_cleaner/simulation/environment/residential/generation/architecture/decorative_window_grids.py`
  — between-glass and printed bar members.
- `src/robot_cleaner/simulation/environment/residential/generation/architecture/operable_windows.py`
  — operating sections, moving frames, and hardware.
- `src/robot_cleaner/simulation/environment/residential/generation/architecture/features.py`
  — bays, corner windows, dormers, clerestories, and conservatory glazing.
- `src/robot_cleaner/simulation/scene/features/glazing/operable_window_models.py`
  — `OperableWindowState`, `WindowOperatingStyle`, `WindowHingeEdge`.
- `src/robot_cleaner/simulation/scene/features/glazing/models.py` —
  `PolygonPaneGeometry`.
- `src/robot_cleaner/simulation/scene/features/glazing/motion_geometry.py` —
  motion frame geometry.
- `src/robot_cleaner/simulation/openusd/complex_glazing.py` — the glazing
  OpenUSD layer.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/features/openings/models.py` for the pane
  surface contract.
- `src/robot_cleaner/simulation/environment/residential/generation/architecture/common.py`
  for apertures and front elevation planes.
- The composition order in [scene architecture](../../architecture.md).

## Generated

- Glazing review renders, motion clips, and manifests under `artifacts/`,
  written per run.
- `tests/simulation/scene/features/glazing/` — planned home for the
  feature-local tests; today they live in
  `tests/environment_generation/test_complex_glazing.py`,
  `tests/environment_generation/test_operable_windows.py`,
  `tests/environment_generation/test_decorative_window_grids.py`, and
  `tests/general/scene/test_casement_motion.py`.
