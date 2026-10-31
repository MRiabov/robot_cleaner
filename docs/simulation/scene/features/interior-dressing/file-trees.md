# Interior dressing file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/interior_dressing/interior_background.py`
  — room shells, curtains, lamps, furniture, and the validator.
- `src/robot_cleaner/simulation/scene/models.py` — the `INTERIOR_BACKDROP`,
  `CURTAIN`, `LAMP`, and `INTERIOR_DECOR` kinds.
- `src/robot_cleaner/simulation/scene/infrastructure/validation/models.py` — the
  `INVALID_INTERIOR_BACKGROUND` reason.
- `src/robot_cleaner/simulation/genesis/environment/review/building_structure.py`
  — the review check that every interior member is kinematic.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/infrastructure/construction/shell_common.py`
  for the house shell profile, levels, and apertures.
- `src/robot_cleaner/simulation/scene/infrastructure/materials.py` for the
  interior materials.
- The composition order in [scene architecture](../../architecture.md).

## Generated

- Interior-background render portfolios and cost reports under `artifacts/`,
  written per run.
- `tests/environment_generation/simulation/scene/features/interior_dressing/`:
  the feature-local tests.
