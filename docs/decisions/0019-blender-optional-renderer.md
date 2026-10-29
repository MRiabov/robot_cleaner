# 0019: Keep OpenUSD And A Renderer-Neutral Offline Lifecycle

Status: Accepted
Date: 2026-10-29
Owner: Maksym Riabov
Related requirements: `ENV-009`, `ENV-010`, `ENV-012`
Related architecture: [Simulation architecture](../software/simulation/architecture.md)
Related decisions: [0016](0016-blender-offline-rendering-authority.md)

Keep OpenUSD and the prepare / render / release contract in
`contracts/rendering/offline.py`. Blender is one optional implementation behind
that contract, not the authoritative static renderer.

Why: the USD export authors from `scene.model` and calls no Genesis API; its only
Genesis reference is a fixture function that happens to live under `genesis/`.
The renderer boundary already exists, so a later Cycles, Filament, or cloud
renderer implements the same three calls without touching callers. Keeping the
imagery costs a fixture move and two sidecar field renames. Making Blender
authoritative would add a Blender-versus-simulator parity corpus and an external
executable to the P0 acceptance path, neither of which P0 uses.

Rejected: authoritative Blender (0016 as written); dropping both USD and Blender,
which removes the structured review imagery and the high-quality renderer seam
for no structural gain now that the USD path is already backend-neutral.

Consequences: `usd-core` and `openimageio` become a `render` extra, because
`usd-core` currently arrives only as a transitive of `genesis-world[usd]`;
`genesis_entity_name` / `genesis_locator` become `entity_name` /
`entity_locator`; 0016 is recorded as rejected, keeping its measured PR #224
findings.
