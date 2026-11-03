# Policy todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| Prediction request probes | Validate [policy ADR 01](ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task) against real model-backed origins: input history length, input media, task variants, latency, and output limits. Revise the entry if an origin cannot use detached input or a task needs unrelated optional fields. | The prediction request contract |
| The window face workability predicate | Implement `assess_window_face_workability` and its outcomes from [policy ADR 04](ADR.md#04-window-face-workability-is-a-policy-decision-on-the-estimated-map) and [the workable window face decision](architecture.md#the-workable-window-face-decision). Remove `JobPane.reachable`, add `JobPane.window_face_id`, and drop the start-time skip; let `plan_working_position` return a search with a rejection; feed the required and best-effort regions to cleaning. | The static pass acceptance; the counted job attempts |
| The working-position search cost | Decide how a working position is searched and how the mast pose is solved: neither the `0.1 m` stand-off grid with `2 cm` pane sampling nor the iterative Newton solver is specified anywhere, and one search takes about `50 s` ([measured](../development-context.md#what-is-measured-and-what-it-was-measured-on)). Candidates: a closed-form solve for the yaw, elevation, and extension chain, or an analytic Jacobian, and a coarse-to-fine stand-off search. | Interactive review (`P`, `Y`, `G`); any per-job planning budget |
| The window face workability tests | Add the no-feasible-position, deferred-map, and scene-declared-manual cases to the window-order and navigation tiers named in their `testing.md`, and keep the predicate revision in the freeze. | The window face workability predicate's acceptance |
| The data-adequacy audit over real samples | Replace the hand-written empty catalogue with a scan that builds samples by seed or an exhaustive condition grid, filters to the consumer's set, and fails `SOURCE_UNVERIFIABLE`. (review `POL-1`) | The model-backed probe programme |
