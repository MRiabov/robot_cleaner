# Backyard file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/backyard/backyard.py`
  — side passages, decks, raised beds, clotheslines, storage, utilities, the
  rear lot edge, and water exclusions.
- `src/robot_cleaner/simulation/scene/infrastructure/construction/rear_garden.py`
  — the rear ground, retaining edge, outbuildings, and the party-wall lot clamp
  that keeps them off the neighbour's side.
- `src/robot_cleaner/simulation/scene/features/backyard/access_models.py` —
  `BackyardAccessPoint`, `ResidentialAccessRoute`, and `ResidentialAccessPlan`.
- `src/robot_cleaner/simulation/scene/features/backyard/access_plan.py`
  — route compilation and the recovery outcomes.
- `src/robot_cleaner/simulation/scene/features/backyard/side_gate_access.py`
  — whether an access is gated.
- `src/robot_cleaner/simulation/infrastructure/openusd/backyard_access.py` — the
  backyard OpenUSD layer.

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
- `tests/environment_generation/simulation/scene/features/backyard/`: the
  feature-local tests.
