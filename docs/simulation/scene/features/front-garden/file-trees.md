# Front garden file trees

## Owned

- `src/robot_cleaner/simulation/scene/features/front_garden/front_garden.py`
  — lawns, bed edging, paths, entrance assemblies, job site edge detail,
  planters, and lightwells.
- `src/robot_cleaner/simulation/scene/features/front_garden/frontage_layout.py`
  — frontage families, frontage placement, and the opening-panel compiler.
- `src/robot_cleaner/simulation/scene/features/front_garden/side_gates.py`
  — side-passage panel selection and gating.
- `src/robot_cleaner/simulation/scene/features/front_garden/operable_gates.py`
  — side-panel motion compilation.
- `src/robot_cleaner/simulation/scene/features/front_garden/garden.py`
  — garden composition and material selection.
- `src/robot_cleaner/simulation/scene/features/front_garden/regions.py` — the
  region tree.
- `src/robot_cleaner/simulation/scene/features/front_garden/garden_models.py` —
  placements and the composition.
- `src/robot_cleaner/simulation/scene/features/front_garden/operable_gate_models.py`
  — `OperableGateState` and `GateHingeEdge`.
- `src/robot_cleaner/simulation/infrastructure/openusd/front_garden_access.py` —
  the front garden OpenUSD layer.

## Documents

- [README](README.md), [requirements](requirements.md),
  [data models](data-models.md), [decisions](ADR.md), [testing](testing.md).

## Shared

- `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` for the door,
  opening, path, and step joins.
- `src/robot_cleaner/simulation/scene/features/backyard/access_models.py` for
  spawn and route truth.
- `src/robot_cleaner/simulation/scene/infrastructure/queries/spatial.py` for
  clearance.

## Generated

- Front-garden render portfolios and manifests under `artifacts/`, written per
  run.
- `tests/environment_generation/simulation/scene/features/front_garden/`:
  the feature-local tests.
