# Street base file trees

## Owned

- `src/robot_cleaner/simulation/scene/infrastructure/assembly/generation.py`
  — road, kerb, verge, footpath, drain, and crossing compilation.
- `src/robot_cleaner/simulation/scene/features/terrain/terrain.py`
  — foundation datum and the frontage access geometry that joins the street.
- `src/robot_cleaner/simulation/scene/features/street_base/neighbourhood.py`
  — the continued street, footpath, verge, and street furniture.
- `src/robot_cleaner/simulation/infrastructure/openusd/street_base.py` — the
  street OpenUSD layer.
- `src/robot_cleaner/simulation/scene/infrastructure/topology.py` — street
  widths and the drive variant.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/infrastructure/construction/frontage_access.py`
  for the frontage access outcomes.
- `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` for the
  entrance and foundation anchors.
- The neighbourhood section of [scene architecture](../../architecture.md).

## Generated

- Street renders and manifests under `artifacts/`, written per run.
- `tests/environment_generation/simulation/scene/features/street_base/`:
  the feature-local tests.
