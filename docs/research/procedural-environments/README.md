# Procedural Environment Research

Research inputs used to define scene grammar, scenario coverage, and review
criteria for procedural Genesis environments:

- [M8 implementation tracker](../../development/tasks/m8-implementation-tracker.md):
  evidence-backed code audit, measured prototype limits, dependency-ordered
  implementation batches, visual-validation protocol, business acceptance model,
  qualification suites, and executable closure criteria.
- [Dublin residential frontage references](./dublin-residential-frontages/README.md):
  14 supplied Google Maps / Street View or owner-provided screenshots, per-image
  decomposition, generator primitives, and robot-policy challenges.
- [Tralee residential frontage references](./tralee-residential-frontages/README.md):
  12 supplied Google Maps / Street View screenshots expanding coverage to
  detached houses, bungalows, deep gardens, wide drives, glazed extensions,
  mature vegetation, and suburban context.
- [Dublin residential street references](./dublin-residential-streets/README.md):
  10 supplied Google Maps / Street View screenshots covering local streets,
  closes, marked and bus corridors, public-green edges, utilities, parking,
  traffic calming, mature street trees, and bounded external context.
- [Tralee residential street references](./tralee-residential-streets/README.md):
  10 supplied Google Maps / Street View screenshots covering estate courts,
  curved and terminal streets, public greens, open-land edges, bungalow streets,
  landscape context, traffic calming, and mature avenues.
- [Backyard procedural requirements](./backyard-requirements.md): owner-declared
  rear-garden access, topology, surfaces, structures/glazing, vegetation,
  clutter/utilities, mission, and recovery checklists; no images supplied yet.
- [Genesis visual-only context research](./genesis-visual-only-context.md):
  verified `KinematicEntity`/`gs.materials.Kinematic()` semantics, conservative
  role assignment, raycasting caveat, and benchmark requirements for
  non-collidable neighbourhood context.
- [Procedural window configuration requirements](./window-configuration-requirements.md):
  open-ended opening-shape, pane-topology, operating-style, projection/reveal,
  glazing, state, semantic, geometry-validation, and coverage checklists.
- [M8 realistic rendering pipeline requirements](./realistic-rendering-pipeline-requirements.md):
  simulator-neutral visual contracts, low-resolution render meshes and LODs,
  surfaces/textures, renderer profiles, asset provenance, performance budgets,
  and evidence requirements.
- [Decision 0001: M8 CC0 asset sourcing and R2 distribution](../../simulation/scene/features/imported-assets/ADR.md#0001-imported-assets-are-curated-cc0-prepared-once-stored-in-r2):
  selective PoC acquisition, initial curated-pack bounds, processing/runtime
  formats, licensing allowlist, and hash-locked delivery contract.
- [M8 terrain and ground-stability requirements](./terrain-and-stability-requirements.md):
  deterministic height fields, residential uneven-ground grammar, conservative
  grass/soft-ground approximation, resolution validation, stability decisions,
  and Genesis evidence.

Research references are evidence inputs, not calibrated geometry or proof of
physical feasibility. Follow the provenance and usage notes in each reference
set before copying, publishing, or using source media outside this repository.
