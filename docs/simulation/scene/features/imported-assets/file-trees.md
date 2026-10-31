# Imported assets file trees

## Owned

- `src/robot_cleaner/simulation/infrastructure/openusd/assets.py` — GLB
  preparation, the derived OpenUSD layer, textures, the material catalogue, and
  the profile manifests.
- `src/robot_cleaner/simulation/infrastructure/openusd/ordinary_asset_catalog.py`
  — the ordinary-object families, origins, profiles, and catalog entries.
- `src/robot_cleaner/simulation/infrastructure/openusd/polyhaven_catalog.py` and
  `src/robot_cleaner/simulation/infrastructure/openusd/blenderkit_catalog.py` —
  the curated upstream sources and their pins.
- `src/robot_cleaner/simulation/infrastructure/openusd/imported_assets.py` —
  OpenUSD composition of the selected catalog.
- `src/robot_cleaner/simulation/scene/features/imported_assets/textures.py` —
  the material texture catalogue and its prepared derivatives.
- `src/robot_cleaner/simulation/infrastructure/assets/store.py` — the asset
  store client.
- `src/robot_cleaner/simulation/infrastructure/assets/distributed_catalog.py` —
  the portable catalog publication and rebasing.
- `src/robot_cleaner/simulation/scene/infrastructure/artifact_contracts.py` —
  the typed data models for scene artifacts.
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
- `src/robot_cleaner/simulation/infrastructure/rendering/runtime_profile.py` for
  `RuntimeRenderProfile`.

## Generated

- `data/` prepared catalogs, prepared GLBs, derived OpenUSD layers, and texture
  derivatives, all ignored by Git.
- `config/assets/locks/` lock manifests, which are tracked.
- `tests/general/simulation/scene/features/imported_assets/` and
  `tests/environment_generation/simulation/scene/features/imported_assets/`:
  the feature-local tests.
