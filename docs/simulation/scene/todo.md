# Scene todo

The owner actions owned here. Part of [the todo index](../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| Window pane naming | Rename `PaneCleanability` to `WindowPaneCleanability` and its uses so the code carries the glossary's window pane term, with no alias. Revisit `pane surface` only where it stays ambiguous. | A consistent naming sweep |
| The scene-intent job specification | Derive the job specification's window pane classes and `expected_manual_pane_count` from `PaneCleanability`, not from the legacy `SceneObject.reachable` flag, and remove the flag from the counted-attempt path. A target pane stays `CLEANABLE` when the policy later finds no working position; that is a policy skip, not an expected-manual pane. | The counted job attempts; the window face workability predicate |
| The scene generator | Owner iteration: the ordinal-467 placement failure, a clean control that no seed can produce, panes selected from tags rather than `PaneSurface`, soiling fields no consumer reads, and ground slabs that float above the terrain instead of being regions of it. (reviews `SC-2`, `SC-3`, `SC-7`, `SC-8`) | Scene acceptance; the policy qualification corpus |
| Profile-free scene sampling | P2: decide whether the training corpus draws uniformly over the fixed profile catalogue or needs a profile-free rule that samples the building form, required and optional features, and difficulty from declared ranges behind the same coherence constraints; if taken, the sampler and a validity measurement over a large draw. | The P2 training corpus's distribution; nothing in P0 or P1 |
| The exported OpenUSD stage in Blender | Owner decision and, if taken, an entry point that exports one random scene's OpenUSD stage and opens it in Blender, so a person judges materials, UVs, and the exporter's hierarchy; the case row follows in [manual-verification.md](manual-verification.md). | Nothing yet; a second case, not a replacement for the review the epic closes on |
