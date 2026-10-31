# Street base file trees

## Owned

- `src/robot_cleaner/simulation/environment/residential/generation/site/generation.py`
  — road, kerb, verge, footpath, drain, and crossing compilation.
- `src/robot_cleaner/simulation/environment/residential/generation/site/terrain.py`
  — foundation datum and the frontage access geometry that joins the street.
- `src/robot_cleaner/simulation/environment/residential/generation/site/neighbourhood.py`
  — the continued street, footpath, verge, and street furniture.
- `src/robot_cleaner/simulation/openusd/street_base.py` — the street OpenUSD
  layer.
- `src/robot_cleaner/simulation/scene/infrastructure/topology.py` — street
  widths and the drive variant.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/environment/residential/generation/site/access.py`
  for the frontage access outcomes.
- `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` for the
  entrance and foundation anchors.
- The neighbourhood section of [scene architecture](../../architecture.md).

## Generated

- Street renders and manifests under `artifacts/`, written per run.
- `tests/simulation/scene/features/street-base/` — planned home for the
  feature-local tests; today they live in
  `tests/environment_generation/test_street_base_stage.py`.
