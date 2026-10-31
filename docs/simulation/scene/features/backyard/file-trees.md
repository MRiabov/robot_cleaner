# Backyard file trees

## Owned

- `src/robot_cleaner/simulation/environment/residential/generation/site/backyard.py`
  — side passages, decks, outbuildings, raised beds, clotheslines, storage,
  utilities, the rear lot edge, and water exclusions.
- `src/robot_cleaner/simulation/scene/features/backyard/access_models.py` —
  `BackyardAccessPoint`, `ResidentialAccessRoute`, and `ResidentialAccessPlan`.
- `src/robot_cleaner/simulation/environment/residential/generation/site/access_plan.py`
  — route compilation and the recovery outcomes.
- `src/robot_cleaner/simulation/environment/residential/generation/site/side_gates.py`
  — whether an access is gated.
- `src/robot_cleaner/simulation/openusd/backyard_access.py` — the backyard
  OpenUSD layer.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/features/front_garden/regions.py` for the
  region tree.
- `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` for the
  rear-door threshold join.
- `src/robot_cleaner/simulation/scene/infrastructure/queries/spatial.py` for
  clearance and support.

## Generated

- Backyard render portfolios and manifests under `artifacts/`, written per run.
- `tests/simulation/scene/features/backyard/` — planned home for the
  feature-local tests; today they live in
  `tests/environment_generation/test_backyard_access.py`,
  `tests/environment_generation/test_backyard_access_stage.py`, and
  `tests/environment_generation/test_residential_access_plan.py`.
