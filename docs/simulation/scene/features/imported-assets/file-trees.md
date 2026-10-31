# Imported assets file trees

## Owned

- `src/robot_cleaner/simulation/openusd/assets.py` — GLB preparation, the
  derived OpenUSD layer, textures, the material catalogue, and the profile
  manifests.
- `src/robot_cleaner/simulation/openusd/ordinary_asset_catalog.py` — the
  ordinary-object families, origins, profiles, and catalog entries.
- `src/robot_cleaner/simulation/openusd/polyhaven_catalog.py` and
  `src/robot_cleaner/simulation/openusd/blenderkit_catalog.py` — the curated
  upstream sources and their pins.
- `src/robot_cleaner/simulation/openusd/imported_assets.py` — OpenUSD
  composition of the selected catalog.
- `src/robot_cleaner/simulation/environment/residential/textures.py` — the
  material texture catalogue and its prepared derivatives.
- `src/robot_cleaner/simulation/assets/store.py` — the asset store client.
- `src/robot_cleaner/simulation/assets/distributed_catalog.py` — the portable
  catalog publication and rebasing.
- `src/robot_cleaner/simulation/evaluation/artifact_contracts.py` — the typed
  data models for scene artifacts.
- `scripts/assets/prepare_imported_asset_catalog.py`,
  `scripts/assets/prepare_polyhaven_catalog.py`,
  `scripts/assets/prepare_residential_textures.py`,
  `scripts/assets/prepare_vegetation_catalog.py`,
  `scripts/assets/asset_store.py` — the preparation and fetch entry points.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).
- [The asset store](../../../../infrastructure/assets.md) for the distribution
  rules, and [rendering](../../../../infrastructure/rendering.md) for the
  profile contract.

## Shared

- `src/robot_cleaner/simulation/scene/models.py` for
  `InteractionRole`.
- `src/robot_cleaner/simulation/scene/infrastructure/materials.py` for
  `SurfaceMaterial`.
- `src/robot_cleaner/evaluation/evidence/visual_rendering.py` for
  `RuntimeRenderProfile`.

## Generated

- `data/` prepared catalogs, prepared GLBs, derived OpenUSD layers, and texture
  derivatives, all ignored by Git.
- `config/assets/locks/` lock manifests, which are tracked.
- `tests/simulation/scene/features/imported-assets/` — planned home for the
  feature-local tests; today they live in
  `tests/general/simulation/test_runtime_assets.py`,
  `tests/general/simulation/test_residential_texture_catalog.py`,
  `tests/general/simulation/test_asset_store.py`,
  `tests/environment_generation/test_distributed_asset_catalog.py`, and
  `tests/environment_generation/test_vegetation_assets.py`.
